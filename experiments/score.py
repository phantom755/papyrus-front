"""Evaluate frozen forecasts using the pinned upstream scorer on CPU."""

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from scipy import ndimage as nd

from .predict import GROUPS, WEIGHTS, digest, groups


def import_scorer(upstream):
    """Run only with an inspected, trusted checkout of RectoLocalScrollSolvers."""
    sys.path.insert(0, str(upstream.resolve()))
    from surfnet.eval.score import summary
    from surfnet.eval.score_gpu import score_surface
    from surfnet.infer.surface import thin_plate_fill

    return score_surface, summary, thin_plate_fill


def deformation(q, valid):
    """Extra diagnostics, reported on the interior of the entire predicted chart."""
    a, b = np.gradient(q, axis=(0, 1))
    core = nd.binary_erosion(valid, iterations=2)
    err = abs(np.linalg.norm(a, axis=-1) - 5.07) + abs(
        np.linalg.norm(b, axis=-1) - 5.07
    )
    jac = np.cross(a, b)
    area = np.linalg.norm(jac, axis=-1)
    unit = jac / np.maximum(0.0001, area[..., None])
    smooth = nd.gaussian_filter(unit, (1.8, 1.8, 0))
    reversed_normal = np.sum(unit * smooth, axis=-1) < 0
    return {
        "small_area_pct": round(100 * float(np.mean(area[core] < 10)), 5),
        "reversed_pct": round(100 * float(np.mean(reversed_normal[core])), 5),
        "step_error_p95": round(float(np.percentile(err[core], 95)), 5),
    }


def method_metrics(res, s):
    err = res["error"][s]
    cov = res["covered"][s]
    if np.any(cov & ~np.isfinite(err)):
        raise ValueError("Invalid reported coverage")
    return {
        "within2": round(float(np.mean(cov & (np.abs(err) < 2))), 6),
        "within6": round(float(np.mean(cov & (np.abs(err) < 6))), 6),
        "coverage": round(float(np.mean(cov)), 6),
    }


def evaluate(path, scorer, transfer):
    score_surface, summary, thin_plate_fill = scorer
    timing = json.loads((path / "timing.json").read_text())
    if timing["weights"] != WEIGHTS or timing["input_sha256"] != digest(
        path / "input.npz"
    ):
        raise ValueError("Inconsistent input or checkpoint")
    methods = {}
    with np.load(path / "forecast.npz") as data:
        for key in ("geometric", "front"):
            methods[key] = (data[key], data[key + "_valid"])
        known_out = data["known"]
        goal = data["requested"]
    with np.load(path / "input.npz") as data:
        xyz, k, s = data["xyz"], data["known"], data["region"]
    if s.sum() != goal.sum() or not np.all(xyz[~k] == -1):
        raise ValueError("Incorrect masking")
    for q, v in methods.values():
        if not np.all(v[known_out]) or not np.array_equal(q[known_out], xyz[k]):
            raise ValueError("A supplied vertex changed")
    if transfer:
        thin = thin_plate_fill(xyz.astype("d"), k, s).astype("f")
        np.save(path / "thin.npy", thin)
        methods["thin"] = thin, k | s
    with np.load(path / "reference.npz") as ref:
        p, n = ref["p"], ref["n"]
        if (
            not np.array_equal(k, ref["k"])
            or not np.array_equal(s, ref["s"])
            or not np.array_equal(xyz[k], p[k])
        ):
            raise ValueError("Wrong reference")
        spacing = None if transfer else float(ref["spacing"])
    result = {"cells": int(s.sum()), "spacing": spacing, "timing": timing}
    maps = {}
    for key, (q, v) in methods.items():
        # max_points affects only the unused reverse-direction diagnostic.
        z = score_surface(
            p,
            n,
            np.ones_like(k),
            s | k,
            s,
            q,
            v,
            device="cpu",
            chunk=320,
            max_points=160,
        )
        metrics = method_metrics(z, s)
        if not transfer:
            metrics.update(summary(z, s, spacing))
        result[key] = {**metrics, **deformation(q, v)}
        maps[key + "_error"] = z["error"].astype("f")
        maps[key + "_covered"] = z["covered"]
    np.savez_compressed(path / "errors.npz", **maps)
    dest = path / "evaluation.json"
    temp = dest.with_suffix(".part")
    temp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    temp.replace(dest)
    return result


def run(data, split, upstream, *, check=lambda: None):
    scorer = import_scorer(upstream)
    torch.set_num_threads(4)
    transfer = split == "transfer"
    metric = "within2" if transfer else "score"
    scores = {}
    for code, paths in groups(data, split):
        for path in paths:
            check()
            start = time.perf_counter()
            out = path / "evaluation.json"
            values = (
                json.loads(out.read_text())
                if out.exists()
                else evaluate(path, scorer, transfer)
            )
            identifier = f"{code}/{path.name}" if transfer else path.name
            scores[identifier] = values
            print(
                identifier,
                *[values[key][metric] for key in ("geometric", "front")],
                round(time.perf_counter() - start, 2),
                "s",
                flush=True,
            )
    if len(scores) != {"development": 33, "held": 47, "transfer": 9}[split]:
        raise ValueError("Incomplete dataset")
    print(
        split,
        metric,
        *[
            round(float(np.mean([v[k][metric] for v in scores.values()])), 6)
            for k in ("geometric", "front")
        ],
        flush=True,
    )
    dest = data / ("scores-" + split + ".json")
    dest.write_text(json.dumps(scores, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("split", choices=(*GROUPS, "transfer"))
    ap.add_argument("upstream", type=Path)
    args = ap.parse_args()
    run(args.data, args.split, args.upstream)

"""Tabulate the frozen forecasts against already published comparison results."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from .fetch import verify

BASELINES = (
    "E",
    "S5",
    "G",
    "GF4Cmed",
    "GF4Cmedx1T",
    "GF4CmedK",
    "GF4Cmedx1TK",
    "RF",
    "RFS",
)
MODELS = ("geometric", "front")
REF = "GF4CmedK"


def kind(spec):
    if spec["kind"] == "fill":
        return "small hole" if spec["size"] <= 80 else "large hole"
    if spec["kind"] == "extend":
        return "extension"
    return "one edge" if spec["layout"] == "side" else "opposed or patch"


def write(dest, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with dest.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=keys, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def row(name, item, case, split):
    info = case["case"]
    if item["cells"] != info["target_cells"] or item["spacing"] != info["spacing_vox"]:
        raise ValueError(name)
    entry = {
        "case": name,
        "split": split,
        "site": name[:9] + "_" + name[-2:],
        "kind": kind(info["case"]),
        "cells": item["cells"],
        "spacing": item["spacing"],
    }
    for label in BASELINES:
        record = case["methods"][label]
        for metric in ("score", "wrong", "coverage", "p50", "seconds"):
            entry[f"{label}_{metric}"] = record[metric]
    for label in MODELS:
        r = item[label]
        entry[label + "_score"] = round(100 * r["score"], 2)
        entry[label + "_wrong"] = round(100 * r["wrong_sheet"], 2)
        for key in (
            "coverage",
            "p50",
            "p90",
            "within2",
            "within6",
            "reversed_pct",
            "small_area_pct",
            "step_error_p95",
        ):
            entry[label + "_" + key] = r[key]
    for short, key in (("geometric", "geometric_s"), ("front", "total_s")):
        entry[short + "_seconds"] = round(item["timing"][key], 5)
    for key in ("geometric_io_s", "io_s", "new_tiles", "tiles"):
        entry[key] = round(item["timing"][key], 5)
    for other in (*BASELINES, "geometric"):
        entry["delta_vs_" + other] = round(
            entry["front_score"] - entry[other + "_score"], 2
        )
    return entry


def aggregate(rows, group, label):
    def array(column):
        return np.array([r[f"{label}_{column}"] for r in rows], dtype=np.float64)

    score = array("score")
    wrong = array("wrong")
    sec = array("seconds")
    delta = np.array([r["front_score"] for r in rows]) - score
    return {
        "group": group,
        "model": label,
        "n": len(rows),
        "mean_score": round(score.mean(), 5),
        "mean_wrong_pct": round(wrong.mean(), 5),
        "fail10": int(np.sum(wrong > 10.0)),
        "fail20": int(np.sum(wrong > 20.0)),
        "median_p50": round(float(np.median(array("p50"))), 5),
        "mean_coverage": round(array("coverage").mean(), 6),
        "mean_s": round(sec.mean(), 5) if np.isfinite(sec).all() else "",
        "front_wins": int(np.sum(delta > 0)),
        "front_losses": int(np.sum(delta < 0)),
        "front_minus_model": round(delta.mean(), 5),
    }


def summarize(rows):
    result = []
    sites = []
    for split in ("held", "development", "all"):
        cases = [r for r in rows if split in (r["split"], "all")]
        groups = [(split, cases)]
        for field in ("site", "kind"):
            for value in sorted({r[field] for r in cases}):
                groups.append(
                    (split + " / " + value, [r for r in cases if r[field] == value])
                )
        for wind in sorted({r["case"][:9] for r in cases}):
            groups.append(
                (split + " / " + wind, [r for r in cases if r["case"][:9] == wind])
            )
        for name, part in groups:
            for model in BASELINES + MODELS:
                result.append(aggregate(part, name, model))
        # Cases at the same location often overlap. Test sensitivity to omitting
        # any one of those blocks. No independence or significance claim.
        for site in sorted({r["site"] for r in cases}):
            leave = [r for r in cases if r["site"] != site]
            sites.append(
                {
                    "group": split,
                    "omitted": site,
                    "n": len(leave),
                    "front": aggregate(leave, split, "front")["mean_score"],
                    "front_minus_GF4CmedK": aggregate(leave, split, REF)[
                        "front_minus_model"
                    ],
                }
            )
    return result, sites


def displacement(forecast, reference, errors):
    """Chart-space movement and reference-space signed bias are distinct."""
    target = forecast["requested"]
    both = target & forecast["front_valid"] & forecast["geometric_valid"]
    if target.sum() != reference["s"].sum() or not both.any():
        raise ValueError("Missing or inconsistent comparison masks")
    d = forecast["front"][both] - forecast["geometric"][both]
    length = np.linalg.norm(d, axis=-1)
    if not np.isfinite(length).all():
        raise ValueError("Nonfinite vertex displacement")
    record = {
        "target": int(target.sum()),
        "both_valid": int(both.sum()),
        "movement_p50": round(float(np.median(length)), 4),
        "movement_p90": round(float(np.quantile(length, 0.90)), 4),
    }
    for name in MODELS:
        keep = reference["s"] & errors[name + "_covered"]
        values = errors[name + "_error"][keep]
        if not np.isfinite(values).all():
            raise ValueError("Nonfinite covered error")
        record[name + "_signed_median"] = (
            round(float(np.median(values)), 4) if values.size else ""
        )
    return record


def review(path):
    with (
        np.load(path / "forecast.npz") as forecast,
        np.load(path / "reference.npz") as reference,
        np.load(path / "errors.npz") as errors,
    ):
        return displacement(forecast, reference, errors)


def tabulate(inputs, upstream, output):
    verify(upstream, "code")
    output.mkdir(exist_ok=True, parents=True)
    ways = json.loads((upstream / "docs" / "results" / "ways.json").read_text())
    results = []
    for split in ("held", "development"):
        cases = json.loads((inputs / ("scores-" + split + ".json")).read_text())
        for name, item in sorted(cases.items()):
            results.append(row(name, item, ways[name], split))
    if len(results) != 80 or {r["case"] for r in results} != set(ways):
        raise ValueError("Need one entry per published case")
    write(output / "cases.csv", results)
    summaries, sites = summarize(results)
    write(output / "groups.csv", summaries)
    write(output / "sensitivity.csv", sites)
    other = json.loads((inputs / "scores-transfer.json").read_text())
    if len(other) != 9:
        raise ValueError("Incomplete transfer set")
    transfer = []
    for case, record in sorted(other.items()):
        for label in ("thin", "geometric", "front"):
            transfer.append(
                {
                    "case": case,
                    "method": label,
                    "cells": record["cells"],
                    **record[label],
                }
            )
    write(output / "transfer.csv", transfer)
    shifts = []
    for item in results:
        case = item["case"]
        details = review(inputs / "tasks" / case)
        shifts.append({"case": case, "split": item["split"], **details})
    for case in sorted(other):
        details = review(inputs / "transfer" / case)
        shifts.append({"case": case, "split": "transfer", **details})
    write(output / "displacement.csv", shifts)
    for entry in summaries:
        if entry["group"] in ("held", "development", "all") and entry["model"] in (
            "G",
            REF,
            *MODELS,
        ):
            print(
                *(
                    entry[k]
                    for k in (
                        "group",
                        "model",
                        "n",
                        "mean_score",
                        "fail10",
                        "mean_wrong_pct",
                        "mean_coverage",
                    )
                )
            )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("upstream", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    tabulate(args.data, args.upstream, args.output)

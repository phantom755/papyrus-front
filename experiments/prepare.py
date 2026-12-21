"""Reproduce the published 80 inputs and three independent mesh-transfer sets."""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import tifffile
import torch
import yaml
from scipy import ndimage as nd

from .fetch import verify
from .predict import SIZES


def load_mesh(path):
    return np.stack(
        [tifffile.imread(path / (c + ".tif")) for c in "xyz"], axis=-1
    ).astype(np.float32)


def save(path, p, n, k, s, spacing=None):
    if np.any(k & s) or not (k.any() and s.any()):
        raise ValueError("Invalid target or seed mask")
    path.mkdir(exist_ok=True, parents=True)
    if (path / "forecast.npz").exists():
        raise FileExistsError("Keep old predictions separate from regenerated tasks")
    # The solver receives none of the hidden coordinates or reference normals.
    q = np.full_like(p, -1)
    q[k] = p[k]
    np.savez_compressed(path / "input.npz", xyz=q, known=k, region=s)
    opts = {} if spacing is None else {"spacing": spacing}
    np.savez_compressed(path / "reference.npz", p=p, n=n, s=s, k=k, **opts)


def mesh(data, short):
    from surfnet.common.geometry import bicubic, grid_normals, grid_steps

    p = load_mesh(data / short).astype(np.float64)
    v = (p > 0).all(-1) & np.isfinite(p).all(-1)
    step = 47.46 / 9.362 / np.asarray(grid_steps(p, v, v))
    h, w = np.floor((np.array(v.shape) - 1) / step).astype(int) + 1
    rr = torch.arange(h, dtype=torch.float64) * step[0]
    cc = torch.arange(w, dtype=torch.float64) * step[1]
    pts = np.empty((h, w, 3), "f")
    nor = np.empty_like(pts)
    valid = np.empty((h, w), bool)
    # Tile only to reduce peak memory. Include extra rows for grid normals.
    for start in range(0, h, 64):
        end = min(h, start + 64)
        lo, hi = max(start - 11, 0), min(end + 11, h)
        row, col = torch.meshgrid(rr[lo:hi], cc, indexing="ij")
        pt, vt = bicubic(torch.as_tensor(p), torch.as_tensor(v), row, col)
        nt, _ = grid_normals(pt, vt)
        sl = slice(start - lo, end - lo)
        pts[start:end] = pt[sl].numpy()
        valid[start:end] = vt[sl].numpy()
        nor[start:end] = nt[sl].numpy()
    return pts, valid, nor


def inputs(data, upstream):
    verify(upstream, "code")
    verify(data, "benchmark")
    sys.path.insert(0, str(upstream.resolve()))
    from surfnet.eval.cases import (
        draft_offsets,
        extent,
        layout,
        place_blocks,
        place_windows,
    )

    torch.set_num_threads(4)
    results = upstream / "docs" / "results"
    published = json.loads((results / "ways.json").read_text())
    subset = {
        s.split()[1]: s.split()[0]
        for s in (results / "subset80.txt").read_text().splitlines()
        if s and not s.startswith("#")
    }
    if len(subset) != 80 or set(subset) != set(published):
        raise ValueError("Unexpected case list")
    generated = []
    for label, config in (("main", "cases.yaml"), ("ctx", "cases_ctx64.yaml")):
        cfg = yaml.safe_load((upstream / "benchmark" / config).read_text())
        rng = np.random.default_rng(cfg["seed"])
        size = max(extent(c) for c in cfg["cases"])
        for surface in cfg["surfaces"]:
            name = surface["name"]
            p, v, n = mesh(data, name[-4:])
            centers = surface.get("centres") or [
                (r + size // 2, c + size // 2) for r, c in place_blocks(v, size, 3, rng)
            ]
            for ci, case in enumerate(cfg["cases"]):
                side = extent(case)
                positions = place_windows(v, side, 3, centers, rng)
                for li, (r, c) in enumerate(positions):
                    k, s = layout(side, case, rng)
                    window = np.s_[r : r + side, c : c + side]
                    if not v[window].all():
                        raise ValueError("Invalid region of reference mesh")
                    # Consume random numbers in upstream order even for skipped cases.
                    if case["kind"] == "correct":
                        draft_offsets(k, s, case, 13.0, rng)
                        continue
                    key = (
                        f"{name}__{ci:02}_{case['kind']}_{case['layout']}"
                        f"_k{case['known']}_s{case['size']}__L{li}"
                    )
                    if subset.get(key) != label:
                        continue
                    info = published[key]["case"]
                    if (
                        info["origin"] != [r, c]
                        or info["extent"] != side
                        or info["known_cells"] != k.sum()
                        or info["target_cells"] != s.sum()
                        or info["case"] != case
                    ):
                        raise ValueError(
                            f"Case does not match upstream manifest: {key}"
                        )
                    save(
                        data / "tasks" / key,
                        p[window],
                        n[window],
                        k,
                        s,
                        info["spacing_vox"],
                    )
                    generated.append(key)
            print(label, name, len(generated), "cases so far", flush=True)
            del p, n, v
    if len(generated) != 80 or set(generated) != set(subset):
        raise ValueError("The expected 80 cases were not generated")


def transfer(data):
    verify(data, "transfer")
    for code, size in SIZES.items():
        base = data / "transfer" / code
        src = base / "source.tifxyz"
        xyz = load_mesh(src)
        if json.loads((src / "meta.json").read_text())["scale"] != [0.05, 0.05]:
            raise ValueError("Expected a 20-voxel source mesh")
        good = np.isfinite(xyz).all(2) & (xyz > 0).all(2)
        inside = nd.distance_transform_cdt(np.pad(good, 1), metric="chessboard")[
            1:-1, 1:-1
        ]
        i, j = np.unravel_index(inside.argmax(), good.shape)
        radius = int(np.ceil((size - 1) * 0.5 * 5.07 / 20) + 4)
        if radius >= inside[i, j]:
            raise ValueError("Invalid source patch")
        crop = xyz[i - radius : i + radius + 1, j - radius : j + radius + 1].astype("d")
        u = radius + (np.arange(size) - (size - 1) / 2) * (5.07 / 20)
        rc = np.meshgrid(u, u, indexing="ij")
        exact = np.stack(
            [nd.map_coordinates(x, rc, order=3) for x in np.moveaxis(crop, 2, 0)], -1
        ).astype("f")
        normal = np.cross(*np.gradient(exact, axis=(0, 1)))
        normal /= np.maximum(1.0e-7, np.linalg.norm(normal, axis=-1, keepdims=True))
        for name, turn in (("forward", 0), ("backward", 2), ("hole", 0)):
            known = np.zeros((size, size), bool)
            if name == "hole":
                known[:] = True
                known[24:-24, 24:-24] = False
            else:
                known[:, :40] = True
            save(
                base / name,
                np.rot90(exact, turn),
                np.rot90(normal, turn),
                known,
                ~known,
            )
        print(code, (int(i), int(j)), size, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--benchmark", type=Path, metavar="UPSTREAM")
    mode.add_argument("--transfer", action="store_true")
    args = parser.parse_args()
    if args.transfer:
        transfer(args.data)
    else:
        inputs(args.data, args.benchmark)

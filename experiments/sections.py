"""Intersect each predicted mesh with exactly the same physical CT planes."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from .ct import CT
from .surfaces import METHODS, SITES, grids


def crossings(q, z):
    """Line segments in both native xy and row/column chart coordinates.

    Triangulate along the upper-left to lower-right diagonal. Opposite
    signs include one side at equality to avoid drawing an edge twice.
    """
    row, col = np.indices(q.shape[:2], dtype=np.float32)
    chart = np.concatenate([q, np.stack((col, row), axis=-1)], axis=-1)
    a, b, c, d = chart[:-1, :-1], chart[:-1, 1:], chart[1:, 1:], chart[1:, :-1]
    triangles = np.stack([a, b, c, a, c, d], axis=2).reshape(-1, 3, 5)
    positive = triangles[:, :, 2] >= z
    ids = np.any(positive, axis=1) & ~np.all(positive, axis=1)
    tri = triangles[ids].astype(np.float64)
    side = positive[ids]
    edge = side != np.roll(side, -1, axis=1)
    p = tri[edge]
    t = np.roll(tri, -1, axis=1)[edge]
    u = (z - p[:, 2]) / (t[:, 2] - p[:, 2])
    crossing = (p + (t - p) * u[:, None]).reshape(-1, 2, 5)
    return crossing[:, :, :2], crossing[:, :, 3:]


def section(source, data, fx, fy, width=640, height=400):
    ref = data["reference"]
    h, w = ref.shape[:2]
    i, j = round(fy * (h - 1)), round(fx * (w - 1))
    x, y, z = map(int, np.rint(ref[i, j]))
    top, left = y - height // 2, x - width // 2
    raw = source.axial(z, top, left, height, width)
    view = np.rint(np.clip((raw.astype("f") - 30.0) * 1.55, 0, 255)).astype(np.uint8)
    record = {
        "origin": [left, top, z],
        "width": width,
        "height": height,
        "index": [i, j],
        "bounds": [w, h],
        "paths": {},
    }
    for label in METHODS:
        xy, uv = crossings(data[label], z)
        xy = xy - [left, top]
        keep = ((xy.max(axis=1) >= 0) & (xy.min(axis=1) < [width, height])).all(axis=1)
        record["paths"][label] = {
            "xy": xy[keep].round(2).reshape(-1, 4).tolist(),
            "uv": uv[keep].round(2).reshape(-1, 4).tolist(),
        }
    return view, record


def render(source, path, dest):
    data = grids(path)
    dest.mkdir(exist_ok=True, parents=True)
    info = {"pitch_um": source.pitch, "sections": []}
    for idx, (fx, fy) in enumerate(((0.5, 0.5), (0.8, 0.75))):
        view, record = section(source, data, fx, fy)
        info["sections"].append(record)
        Image.fromarray(view).save(dest / f"axial-{idx}.png")
        print(
            dest.name,
            idx,
            record["origin"],
            [len(record["paths"][k]["xy"]) for k in METHODS],
            flush=True,
        )
    (dest / "sections.json").write_text(json.dumps(info, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("site", choices=sorted(SITES))
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    code, sub = SITES[args.site]
    scan = CT(args.data / "ct", code, offline=args.offline)
    scan.check_metadata()
    render(scan, args.data / sub, args.data / "views" / args.site)

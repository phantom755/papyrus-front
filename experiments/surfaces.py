"""Render matched unwrapped regions directly from native CT and saved coordinates."""

import argparse
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from .ct import CT

SITES = {
    "w058-L0": ("0139", "tasks/0139_w058__07_extend_side_k40_s320__L0"),
    "w058-L1": ("0139", "tasks/0139_w058__07_extend_side_k40_s320__L1"),
    "w059-L0": ("0139", "tasks/0139_w059__03_fill_ring_k20_s250__L0"),
    "w059-L2": ("0139", "tasks/0139_w059__06_extend_side_k40_s160__L2"),
    "0211": ("0211", "transfer/0211/forward"),
    "0841": ("0841", "transfer/0841/forward"),
    "1447": ("1447", "transfer/1447/forward"),
}
METHODS = ("thin", "geometric", "front", "reference")


def crop(q, s):
    (sl,) = nd.find_objects(s.astype(np.uint8))
    if not s[sl].all() or np.any(q[sl] < 0) or not np.isfinite(q[sl]).all():
        raise ValueError("Rendering requires a populated nominal rectangle")
    return q[sl].copy()


def grids(path):
    with np.load(path / "reference.npz") as d:
        s = d["s"]
        data = {"reference": crop(d["p"], s)}
    with np.load(path / "forecast.npz") as d:
        for key in ("geometric", "front"):
            data[key] = crop(d[key], d["requested"])
    data["thin"] = crop(np.load(path / "thinvis.npy"), s)
    if len({q.shape for q in data.values()}) != 1:
        raise ValueError("Inconsistent grid extent")
    return data


def prepare_thin(path, upstream):
    from .score import import_scorer

    filename = path / "thinvis.npy"
    if filename.exists():
        return
    _, _, thin_plate_fill = import_scorer(upstream)
    with np.load(path / "input.npz") as f:
        p = thin_plate_fill(f["xyz"].astype("d"), f["known"], f["region"])
    np.save(filename, p.astype("f"))


def raster(source, q, *, resolution=5, depths=(-2.0, 0.0, 2.0)):
    """Three fixed native planes, obtained by cubic chart and linear CT sampling."""
    source.near(q, np.ones(q.shape[:2], bool))
    h, w = q.shape[:2]
    dr, dc = np.gradient(q, axis=(0, 1))
    n = np.cross(dr, dc)
    n = n / np.maximum(1.0e-5, np.linalg.norm(n, axis=-1, keepdims=True))
    dims = ((h - 1) * resolution + 1, (w - 1) * resolution + 1)
    out = np.empty((*dims, len(depths)), np.uint8)
    cols = np.arange(dims[1], dtype="f") / resolution
    channels = [
        nd.spline_filter(a, order=3, mode="reflect") for a in np.moveaxis(q, 2, 0)
    ]
    for lo in range(0, dims[0], 96):
        hi = min(lo + 96, dims[0])
        rows = np.arange(lo, hi, dtype="f") / resolution
        grid = np.meshgrid(rows, cols, indexing="ij")
        x = np.stack(
            [
                nd.map_coordinates(
                    a, grid, output=np.float32, order=3, mode="reflect", prefilter=False
                )
                for a in channels
            ],
            axis=-1,
        )
        z = np.stack(
            [
                nd.map_coordinates(a, grid, order=1, mode="nearest")
                for a in np.moveaxis(n, 2, 0)
            ],
            axis=-1,
        )
        z /= np.maximum(1.0e-5, np.linalg.norm(z, axis=-1, keepdims=True))
        samples = (
            x[:, :, None, :]
            + z[:, :, None, :] * np.array(depths, "f")[None, None, :, None]
        )
        out[lo:hi] = np.rint(source.sample(samples)).clip(0, 255).astype(np.uint8)
    return out


def contrast(raw):
    """One fixed linear tone curve plus high pass on every comparable view."""
    x = raw.astype("f")
    y = 0.88 * (x - 94.0) + 1.75 * (x - nd.gaussian_filter(x, 18.0))
    y = np.where(x < 0.5, 0.0, y + 125.0)
    return np.rint(np.clip(y, 0, 255)).astype(np.uint8)


def project(source, path, dest, keys=METHODS, *, check=lambda: None):
    dest.mkdir(parents=True, exist_ok=True)
    data = grids(path)
    for label in keys:
        check()
        start = time.perf_counter()
        filename = dest / (label + ".npy")
        if not filename.exists():
            planes = raster(source, data[label])
            with filename.with_suffix(".part").open("wb") as f:
                np.save(f, planes)
            filename.with_suffix(".part").replace(filename)
        planes = np.load(filename)
        average = planes.mean(axis=-1)
        raw = contrast(average)
        Image.fromarray(raw).save(dest / (label + ".png"))
        print(
            dest.name,
            label,
            raw.shape,
            "nonzero",
            round(float((average > 0).mean()), 5),
            "percentiles",
            np.percentile(average, [2, 50, 98]).round(1),
            round(time.perf_counter() - start, 1),
            "s",
            flush=True,
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("data", type=Path)
    cli.add_argument("upstream", type=Path)
    cli.add_argument("site", choices=sorted(SITES))
    cli.add_argument("--offline", action="store_true")
    args = cli.parse_args()
    code, relative = SITES[args.site]
    folder = args.data / relative
    prepare_thin(folder, args.upstream)
    scanner = CT(args.data / "ct", code, offline=args.offline)
    scanner.check_metadata()
    project(scanner, folder, args.data / "views" / args.site)

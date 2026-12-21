"""Make 168 training and 12 validation examples without touching benchmark meshes."""

import argparse
from functools import lru_cache
from pathlib import Path

import numpy as np
import tifffile
from scipy import ndimage as nd

from papyrus_front._geometry import calibrate, normals
from papyrus_front.open_data import public_field
from papyrus_front.trace import solve

from .distance import error
from .fetch import verify

TRAIN = (23, 25, 27, 29, 31, 33, 35, 37, 39, 40, 47, 48, 49, 50)
VALIDATE = (51, 52)


def mesh_input(data, num):
    if num not in TRAIN + VALIDATE:
        raise ValueError("Only the training and validation windings are permitted here")
    base = data / f"w{num:03d}"
    return np.stack(
        [tifffile.imread(base / (k + ".tif")) for k in "xyz"], axis=-1
    ).astype("f")


@lru_cache(2)
def centers(data, num):
    """Generate well separated sites in the valid interior of one chart."""
    p = mesh_input(data, num)
    v = (p > 0).all(-1) & np.isfinite(p).all(-1)
    cells = np.transpose(
        np.where(nd.distance_transform_cdt(np.pad(v, 1))[1:-1, 1:-1] > 41)
    )
    r = np.random.default_rng(214345 + 17 * num)
    todo = cells[r.permutation(len(cells))]
    result = []
    for a in [64, 46, 28, 18]:
        for x in todo:
            if all(np.max(abs(y - x)) >= a for y in result):
                result.append(x)
            if len(result) == 12:
                return p, np.array(result)
    raise ValueError(f"Could not place training windows in {num}")


def chart(data, num, j):
    mesh, locations = centers(data, num)
    r, c = locations[j]
    # A little padding ensures correct supervisory distances even at the edge of a forecast.
    data = mesh[r - 40 : r + 41, c - 40 : c + 41].astype("d")
    if not (data > 0).all():
        raise ValueError("Missing reference sample")
    delta = (np.arange(256) - 127.5) * 0.247 + 40
    grid = np.array(np.meshgrid(delta, delta, indexing="ij"))
    q = np.stack(
        [nd.map_coordinates(x, grid, order=3) for x in np.moveaxis(data, 2, 0)], axis=-1
    )
    turn = (num + j) % 2
    if turn:
        q = np.rot90(q, 2)
    return np.ascontiguousarray(q, "f"), [int(r), int(c), turn]


def partial(full, num, j):
    p = full[32:-32, 32:-32]

    t = np.zeros((192, 192), bool)
    m = (num * 7 + j * 3) % 10
    border = [8, 16, 24, 32, 8, 24, 16, 16, 16, 12][m]
    if m < 6:
        t[:, border:] = True
        known = ~t
    else:
        t[border:-border, border:-border] = True
        known = ~t
        if m == 9:
            known[:border, :] = False
            known[-border:, :] = False
            known[:, :border][t[:, border] == 0] = False
            known[:, -border:][t[:, border] == 0] = False
    return np.where(known[..., None], p, -1.0), known, t


def sample(data, num, index, field):
    full, center = chart(data, num, index)
    xyz, k, s = partial(full, num, index)
    geometry = solve(field, xyz, k, s, overhang=False)
    q, v = geometry.xyz, geometry.valid
    if not np.array_equal(v, k | s) or not np.array_equal(xyz[k], q[k]):
        raise ValueError("Incomplete initial trace")
    cal = calibrate(field, xyz, k)
    n = normals(q, v, 1.8)
    r = np.zeros(v.shape + (65,), np.uint8)
    r[v] = np.rint(field.profiles(q[v], n[v]) * 10.0).astype(np.uint8)
    # The target is a signed displacement measured on a larger annotation.
    # Reject projections too far from the tangent footprint or depth support.
    mag, lat = error(q, n, v, full, np.ones(full.shape[:2], bool))
    y = np.zeros(v.shape, np.float32)
    y[v] = mag
    sup = np.zeros_like(v)
    sup[v] = (lat < 3.0) & (abs(mag) < 22.0)
    sup &= v & ~k
    if not np.isfinite(y).all() or not sup.any():
        raise ValueError("Invalid labels")
    return {
        "q": q,
        "n": n,
        "v": v,
        "k": k,
        "r": r,
        "y": y,
        "sup": sup,
        "b": cal.as_array(),
        "center": center,
        "num": num,
    }


def records():
    for num in TRAIN + VALIDATE:
        for idx in range(6 if num in VALIDATE else 12):
            yield num, idx, f"w{num:03d}_{idx:02d}.npz"


def generate(data, offline=False, limit=None):
    verify(data, "training")
    folder = data / "correction"
    folder.mkdir(exist_ok=True)
    count = 0
    for num, idx, name in records():
        dest = folder / name
        if dest.exists():
            continue
        if limit is not None and count >= limit:
            break
        with public_field(
            "0139", data / "cache", max_tiles=365, workers=3, offline=offline
        ) as field:
            arrays = sample(data, num, idx, field)
            print(
                name,
                len(field.tiles),
                "tiles",
                int(np.sum(arrays["sup"])),
                "targets",
                flush=True,
            )
        with dest.with_suffix(".part").open("wb") as f:
            np.savez(f, **arrays)
        dest.with_suffix(".part").replace(dest)
        count += 1


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("data", type=Path)
    cli.add_argument("--offline", action="store_true")
    cli.add_argument("--limit", type=int, help="maximum number of new training records")
    opts = cli.parse_args()
    generate(opts.data, opts.offline, opts.limit)

"""Anchor-preserving growth and repair of rectangular, regularly sampled charts."""

from dataclasses import dataclass
from operator import index

import numpy as np

from ._geometry import PITCH, advance, bounds, bridge, calibrate


@dataclass
class Trace:
    """A tifxyz-compatible chart. Coordinates are float32, in x,y,z voxel order.

    `source_origin` is the original array's (row, column) in this array.
    It can be negative when blank outer rows have been removed. `known` marks
    the preserved vertices. `requested` marks the nominal target without
    the lateral and leading overhang of a one-sided trace. `support` holds
    the network's mass within two voxels of the chosen residual. This is
    an uncalibrated diagnostic on predicted vertices. Elsewhere it is NaN.
    """

    xyz: np.ndarray
    known: np.ndarray
    valid: np.ndarray
    requested: np.ndarray
    source_origin: tuple
    support: np.ndarray
    pitch: float

    @property
    def added(self):
        return self.valid & ~self.known


def _arguments(field, xyz, known, region, pitch):
    x = np.asarray(xyz)
    k = np.asarray(known)
    s = np.asarray(region)
    if k.ndim != 2 or s.shape != k.shape or x.shape != (*k.shape, 3):
        raise ValueError("Expected (rows, cols, 3) coordinates and two matching masks")
    if k.dtype != bool or s.dtype != bool:
        raise TypeError("known and region must be boolean arrays")
    if x.dtype.kind != "f":
        raise TypeError("Pass coordinates in floating point")
    if np.any(k & s):
        raise ValueError("Cannot replace supplied anchors")
    if not k.any():
        raise ValueError("Need at least one strip of known coordinates")
    r, c = bounds(s)
    if not np.all(s[r, c]) or min(r.stop - r.start, c.stop - c.start) < 4:
        raise ValueError("Target must be a filled rectangle at least 4 by 4")
    if not 3.5 <= pitch <= 6.5:
        raise ValueError(
            "Use a grid pitch near 5 voxels. Resample a coarse mesh before growth."
        )
    # Scrub every hidden value before estimating anything, including calibration.
    p = np.full(x.shape, -1, dtype=np.float32)
    anchor = x[k].astype(np.float32)
    if (
        not np.isfinite(anchor).all()
        or np.any(anchor < 0)
        or np.any(anchor >= field.shape[::-1])
    ):
        raise ValueError("An anchor lies outside the surface volume")
    p[k] = anchor
    # Reject duplicate or collinear seed grids and common unit mistakes (e.g.
    # a native 20-voxel seed directly alongside a 5-voxel growth step).
    local = k[:-1, :-1] & k[1:, :-1] & k[:-1, 1:]
    if local.sum() < 4:
        raise ValueError("Provide at least four two-dimensional seed neighborhoods")
    dr = p[1:, :-1][local] - p[:-1, :-1][local]
    dc = p[:-1, 1:][local] - p[:-1, :-1][local]
    for delta in (dr, dc):
        spacing = np.median(np.linalg.norm(delta, axis=1))
        if not 0.36 * pitch < spacing < 2.45 * pitch:
            raise ValueError("Seed spacing does not match the requested pitch")
    if np.median(np.linalg.norm(np.cross(dr, dc), axis=1)) < 0.1 * pitch**2:
        raise ValueError("Degenerate two-dimensional seed")
    return p, k.copy(), s.copy()


def _one_side(known, region):
    """Detect a dense seed on a single edge in any of the four directions."""
    for turns in range(4):
        k = np.rot90(known, turns)
        y, x = bounds(np.rot90(region, turns))
        seed = k[y, : x.start]
        if seed.sum() != k.sum():
            continue
        first = int(np.where(np.any(seed, axis=0))[0][0])
        if x.start - first < 4 or not np.all(seed[:, first:]):
            raise ValueError("Use a complete one-sided seed at least four cells wide")
        return turns, y, x, first
    return None


def _grow(field, p, k, s, cal, side, pitch, overhang):
    turns, y, x, first = side
    seed = np.rot90(p, turns)[y, first : x.start]
    height, width = seed.shape[:2]
    n = x.stop - x.start
    margin = int(0.075 * n + 0.5) if overhang else 0
    extra = int(0.06 * n + 0.5) if overhang else 0
    predicted, _ = advance(
        field, seed, n + extra, offset=cal.shift * 0.85, margin=margin, pitch=pitch
    )
    q = np.full((height + 2 * margin, width + n + extra, 3), -1, np.float32)
    q[margin : margin + height, :width] = seed
    q[:, width:] = predicted
    observed = np.zeros(q.shape[:2], bool)
    goal = observed.copy()
    observed[margin : margin + height, :width] = True
    goal[margin : margin + height, width : width + n] = True
    observed = np.rot90(observed, -turns).copy()
    goal = np.rot90(goal, -turns).copy()
    q = np.rot90(q, -turns).copy()
    origin = tuple(a.start - b.start for a, b in zip(bounds(observed), bounds(k)))
    return q, observed, goal, origin


def solve(field, xyz, known, region, *, corrector=None, pitch=PITCH, overhang=True):
    """Trace into one rectangular region adjoining a strip, ring or partial frame.

    A complete one-sided seed produces a new chart cropped around that seed.
    Other layouts retain the input canvas. A missing or nonphysical prediction
    is masked. Invalid vertices are stored as (-1,-1,-1). Set `overhang=False`
    to stop exactly at the requested border. Supply an optional `Corrector` to
    apply the learned normal displacements. A trace can still switch layers.
    """
    p, k, s = _arguments(field, xyz, known, region, pitch)
    cal = calibrate(field, p, k)
    side = _one_side(k, s)
    if side is not None:
        q, fixed, goal, origin = _grow(field, p, k, s, cal, side, pitch, overhang)
        # In a side trace there can be blank overhang above/below the seed.
        active = fixed | goal | np.any(q != -1, axis=2)
    else:
        q = bridge(field, p, k, s, cal, pitch)
        fixed, goal, origin = k, s, (0, 0)
        active = k | s
    if not np.isfinite(q[active]).all():
        raise ArithmeticError("Unstable trace. Check seed orientation and spacing.")
    support = np.full(fixed.shape, np.nan, dtype=np.float32)
    if corrector is not None:
        q, support = corrector.refine(field, q, active, fixed, cal)
    valid = active & np.all((q >= 0) & (q < field.shape[::-1]), axis=-1)
    q[~valid] = -1.0
    support[~valid] = np.nan
    if not np.array_equal(q[fixed], p[k]) or not valid[fixed].all():
        raise ArithmeticError("A known point changed during growth")
    return Trace(q, fixed, valid, goal, origin, support, pitch)


def extend(field, seed, cells, *, side="right", **options):
    """Extend a dense seed rectangle by `cells` on one edge."""
    seed = np.asarray(seed)
    cells = index(cells)
    if seed.ndim != 3 or seed.shape[2] != 3 or min(seed.shape[:2]) < 4 or cells < 4:
        raise ValueError("Provide at least a 4×4 seed and at least four new cells")
    if side not in ("left", "right", "top", "bottom"):
        raise ValueError("side must be one of left, right, top, bottom")
    ny, nx = seed.shape[:2]
    shape = (ny + cells, nx) if side in ("top", "bottom") else (ny, nx + cells)
    p = np.full((*shape, 3), -1, dtype=np.float32)
    k = np.zeros(shape, dtype=bool)
    r = cells if side == "top" else 0
    c = cells if side == "left" else 0
    p[r : r + ny, c : c + nx] = seed
    k[r : r + ny, c : c + nx] = True
    return solve(field, p, k, ~k, **options)

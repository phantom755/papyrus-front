"""Read and write standard tifxyz quadmeshes without modifying source segments."""

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import tifffile
from scipy.interpolate import CubicSpline


@dataclass
class Chart:
    xyz: np.ndarray
    valid: np.ndarray
    pitch: float


def read(path, *, pitch=None):
    """Load a tifxyz directory, preserving the -1 sentinel and float32 anchors.

    An explicit pitch in voxels overrides meta.json. Anisotropic native grids
    require external remeshing. The solver expects nearly square cells.
    """
    path = Path(path)
    if pitch is None:
        meta = json.loads((path / "meta.json").read_text(encoding="utf-8-sig"))
        if meta.get("format") != "tifxyz":
            raise ValueError("Expected a tifxyz metadata record")
        scale = np.asarray(meta["scale"], dtype="d")
        if scale.shape != (2,) or not np.isfinite(scale).all() or not np.all(scale > 0):
            raise ValueError("Expected positive x and y scales in samples per voxel")
        if not np.isclose(scale[0], scale[1], rtol=1e-3):
            raise ValueError("Remesh the anisotropic seed on a square grid")
        pitch = 1.0 / float(scale.mean())
    if not np.isfinite(pitch) or pitch <= 0:
        raise ValueError("Grid pitch must be positive and finite")
    layers = []
    for name in "xyz":
        layer = tifffile.imread(path / (name + ".tif"))
        if layer.ndim != 2 or layer.dtype.kind != "f":
            raise ValueError("Expected 2D floating point coordinate images")
        layers.append(layer)
    xyz = np.stack(layers, axis=-1).astype(np.float32, copy=False)
    valid = np.isfinite(xyz).all(-1) & (xyz >= 0).all(-1)
    if not valid.any() or not (xyz[~valid] == -1).all():
        raise ValueError("Use a nonempty chart with (-1,-1,-1) for each absent vertex")
    return Chart(xyz, valid, float(pitch))


def rectangle(shape, box):
    """Return the indexing slices for a half-open top,left,bottom,right box."""
    top, left, bottom, right = box
    if not (0 <= top < bottom <= shape[0] and 0 <= left < right <= shape[1]):
        raise ValueError("Box must lie entirely inside the input")
    return np.s_[top:bottom, left:right]


def seed_from_chart(chart, box=None, factor=1):
    """Take a dense seed only, optionally subdividing each interval uniformly.

    Factor 4 converts a 20-voxel native chart to a 5-voxel chart. Known
    vertices lie on the subdivided grid and are copied back exactly.
    """
    if not isinstance(factor, int) or not 1 <= factor <= 16:
        raise ValueError("Use an integer subdivision factor from 1 to 16")
    sl = rectangle(chart.valid.shape, box) if box is not None else np.s_[:, :]
    valid = chart.valid[sl]
    if min(valid.shape) < 4 or not valid.all():
        raise ValueError("Select a dense seed rectangle at least four cells across")
    original = chart.xyz[sl]
    pitch = chart.pitch / factor
    if not 3.5 <= pitch <= 6.5:
        raise ValueError("Select a subdivision yielding a grid step near 5 voxels")
    if factor == 1:
        return original.copy(), pitch
    dense = original
    for axis in (0, 1):
        length = dense.shape[axis]
        knots = np.arange(length)
        query = np.arange((length - 1) * factor + 1) / factor
        dense = CubicSpline(knots, dense, axis=axis)(query).astype(np.float32)
    dense[::factor, ::factor] = original
    return dense, pitch


def write(path, chart):
    """Write x/y/z.tif and meta.json. Refuse to merge with an existing directory."""
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise FileExistsError(path)
    xyz = np.asarray(chart.xyz, dtype=np.float32)
    valid = np.asarray(chart.valid)
    if (
        valid.dtype != bool
        or valid.ndim != 2
        or valid.shape + (3,) != xyz.shape
        or not valid.any()
    ):
        raise ValueError("Inconsistent or empty output")
    points = xyz[valid]
    pitch = float(chart.pitch)
    if (
        not np.isfinite(points).all()
        or np.any(points < 0)
        or not np.isfinite(pitch)
        or pitch <= 0
    ):
        raise ValueError("Cannot write nonphysical coordinates or scale")
    clean = np.where(valid[..., None], xyz, np.float32(-1))
    meta = {
        "bbox": [points.min(0).tolist(), points.max(0).tolist()],
        "format": "tifxyz",
        "scale": [1.0 / pitch, 1.0 / pitch],
        "type": "seg",
        "uuid": path.name.removesuffix(".tifxyz"),
    }
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        dest = Path(tmp) / "new"
        dest.mkdir()
        for j, name in enumerate("xyz"):
            tifffile.imwrite(
                dest / (name + ".tif"),
                np.ascontiguousarray(clean[:, :, j]),
                photometric="minisblack",
                metadata=None,
            )
        (dest / "meta.json").write_text(
            json.dumps(meta, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        dest.rename(path)

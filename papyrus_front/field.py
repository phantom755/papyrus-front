"""Load small regions of a binary z,y,x volume on demand for a single trace."""

import ctypes as C
import itertools
import math
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from operator import index
from pathlib import Path

import numpy as np

from .build import library_path

TILE = 192
TILE_BYTES = TILE**3 // 8
RADIUS = 32


@lru_cache(maxsize=1)
def _library():
    filename = library_path()
    if not filename.is_file():
        raise RuntimeError(
            "Compile the sampler first with python -m papyrus_front.build"
        )
    dll = C.CDLL(str(filename))

    def ptr(t):
        return np.ctypeslib.ndpointer(dtype=t, flags="C_CONTIGUOUS, ALIGNED")

    types = [
        ptr(np.int32),
        ptr(np.uint8),
        ptr(np.int32),
        ptr(np.float32),
        ptr(np.float32),
        C.c_size_t,
        ptr(np.float32),
        C.c_float,
    ]
    dll.field.argtypes = [*types, C.c_float]
    dll.field.restype = None
    dll.profile.argtypes = types
    dll.profile.restype = None
    return dll


def _shape(values):
    values = tuple(map(index, values))
    if len(values) != 3 or min(values) < 1 or max(values) > 10_000_000:
        raise ValueError("Expected a three-dimensional z,y,x volume")
    return values


def _arrays(points, normals):
    p, n = [
        np.require(x, dtype=np.float32, requirements=["C", "A"])
        for x in (points, normals)
    ]
    if p.ndim < 2 or p.shape != n.shape or p.shape[-1] != 3:
        raise ValueError("Points and normals must have the same shape (..., 3)")
    if not np.isfinite(p).all() or (p.size and np.max(np.abs(p)) > 10_001_000):
        raise ValueError("Invalid coordinates")
    # A vanishing normal is allowed on singular nodes. It yields no useful depth change.
    if not np.isfinite(n).all() or np.any(np.sum(n * n, axis=-1) > 1.001):
        raise ValueError("Normals must be finite with length at most one")
    return p, n


def binary_tile(tile, extent):
    """Validate binary input, zero pad a partial edge tile, pack along x."""
    tile = np.asarray(tile)
    if tile.shape != extent or tile.dtype.kind not in "bu":
        raise ValueError(f"Expected a bool or unsigned integer tile of shape {extent}")
    if (
        tile.dtype != np.bool_
        and tile.max() > 1
        and (tile.max() != 255 or np.any((tile != 0) & (tile != 255)))
    ):
        raise ValueError("Supply a binary surface prediction (0/1 or 0/255)")
    if extent != (TILE,) * 3:
        padded = np.zeros((TILE,) * 3, dtype=np.uint8)
        padded[tuple(slice(n) for n in extent)] = tile
        tile = padded
    return np.packbits(tile, axis=2, bitorder="little")


class Field:
    """Packed, bounded, lazy surface volume.

    `volume` implements `shape` and three-axis slice indexing in z,y,x order.
    A numpy array, memory map or level of a zarr pyramid works. For custom
    backends use `from_tiles`. Callers pass local voxel coordinates in x,y,z
    order. Use one instance per concurrent solver. Use a context manager to
    release worker threads promptly. Cached tiles are never silently dropped.
    """

    def __init__(self, volume, *, max_tiles=768, workers=1):
        def fetch(key, extent):
            slices = tuple(slice(i * TILE, i * TILE + n) for i, n in zip(key, extent))
            return volume[slices]

        self._init(volume.shape, fetch, max_tiles, workers)

    @classmethod
    def from_tiles(cls, shape, fetch, *, max_tiles=768, workers=1):
        """`fetch((iz, iy, ix), (nz, ny, nx))` returns an unpadded binary tile."""
        field = cls.__new__(cls)
        field._init(shape, fetch, max_tiles, workers)
        return field

    @classmethod
    def from_zarr(cls, path, **options):
        """Open a local zarr array. For an OME-Zarr group give the level path."""
        import zarr

        volume = zarr.open_array(str(Path(path)), mode="r")
        return cls(volume, **options)

    def _init(self, shape, fetch, max_tiles, workers):
        self.shape = _shape(shape)
        xyz = tuple((n + TILE - 1) // TILE for n in self.shape[::-1])
        if math.prod(xyz) > 20_000_000:
            raise ValueError("Volume block index too large. Pass a subvolume.")
        if not (1 <= index(workers) <= 16 and 1 <= index(max_tiles) <= 8192):
            raise ValueError("workers must be 1..16 and max_tiles must be 1..8192")
        self._fetch = fetch
        self._map = np.full(xyz, -1, np.int32)
        capacity = min(math.prod(xyz), max_tiles)
        self._data = np.zeros((capacity, TILE, TILE, TILE // 8), np.uint8)
        self._descriptor = np.array([*xyz, capacity, 0, 0, 0], np.int32)
        self._pool = ThreadPoolExecutor(workers) if workers > 1 else None
        self._keys = []
        self._closed = False
        self.load_seconds = 0.0

    def __enter__(self):
        if self._closed:
            raise RuntimeError("Field is closed")
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        if self._pool is not None:
            self._pool.shutdown()
        self._closed = True
        self._data = None

    @property
    def tiles(self):
        """Ordered z,y,x tile indices fetched so far."""
        return tuple(self._keys)

    @property
    def packed_bytes(self):
        return len(self._keys) * TILE_BYTES

    def _load(self, key):
        extent = tuple(min(TILE, n - i * TILE) for i, n in zip(key, self.shape))
        tile = self._fetch(key, extent)
        return binary_tile(tile, extent)

    def _ensure(self, points, radius):
        if self._closed:
            raise RuntimeError("Field is closed")
        if not points.size:
            return
        lo = np.floor((points.reshape(-1, 3) - (radius + 1)) / TILE).astype(np.int32)
        hi = np.floor((points.reshape(-1, 3) + (radius + 1)) / TILE).astype(np.int32)
        # Tiles outside the physical volume have zero support. All search
        # diameters are smaller than TILE so two indices per axis suffice.
        shape = self._map.shape
        np.clip(lo, 0, np.subtract(shape, 1), out=lo)
        np.clip(hi, 0, np.subtract(shape, 1), out=hi)
        axes = [(a, b) if np.any(a != b) else (a,) for a, b in zip(lo.T, hi.T)]
        wanted = []
        for x, y, z in itertools.product(*axes):
            absent = self._map[x, y, z] < 0
            if np.any(absent):
                wanted.append((x[absent] * shape[1] + y[absent]) * shape[2] + z[absent])
        if not wanted:
            return
        start = time.perf_counter()
        encoded = np.unique(np.concatenate(wanted))
        count = len(self._keys) + len(encoded)
        if count > len(self._data):
            raise MemoryError(
                f"Need at least {count} tiles. Increase max_tiles or shorten the trace."
            )
        xyz = np.column_stack(np.unravel_index(encoded, shape))
        keys = [tuple(map(int, coord[::-1])) for coord in xyz]
        # Bounded batches avoid retaining all returned tiles if one fetch stalls.
        for off in range(0, len(keys), 12):
            part = keys[off : off + 12]
            mapper = self._pool.map if self._pool else map
            for key, tile in zip(part, mapper(self._load, part)):
                idx = len(self._keys)
                self._data[idx] = tile
                self._map[key[::-1]] = idx
                self._keys.append(key)
        self.load_seconds += time.perf_counter() - start

    def _invoke(self, which, points, normals, width, radius, *params):
        p, n = _arrays(points, normals)
        self._ensure(p, radius)
        out = np.zeros((*p.shape[:-1], width), np.float32)
        if p.size:
            fn = getattr(_library(), which)
            fn(self._descriptor, self._data, self._map, p, n, p.size // 3, out, *params)
        return out

    def estimate(self, points, normals, r=8.6, d=4.8):
        """Return the oriented local normal, signed displacement and support."""
        if not 1.0 < d <= r <= 12.0:
            raise ValueError("Use axis radii 1 < d <= r <= 12")
        a = self._invoke("field", points, normals, 5, r, r, d)
        return a[..., :3], a[..., 3:4], a[..., 4:5]

    def profiles(self, points, normals):
        """Average nine rays, twice weighting the center. Depth is -32..32."""
        return self._invoke("profile", points, normals, 65, RADIUS + 6, 1.65)

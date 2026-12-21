"""Sample native X-ray CT for illustrations. Independent of the forecast."""

import itertools
import json
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy import ndimage as nd

from papyrus_front.open_data import BUCKET, download, save

VOLUMES = {
    "1447": [
        "PHerc1447/volumes/20250521151220-8.640um-1.2m-116keV-masked.zarr/0/",
        8.64,
        [24297, 8343, 8343],
    ],
    "0139": [
        "PHerc0139/volumes/20250728140407-9.362um-1.2m-113keV-masked.zarr/0/",
        9.362,
        [20974, 6621, 6621],
    ],
    "0211": [
        "PHerc0211/volumes/20250821151803-9.362um-1.2m-113keV-masked.zarr/0/",
        9.362,
        [19416, 7948, 7948],
    ],
    "0841": [
        "PHerc0841/volumes/20250821151531-9.366um-1.2m-113keV-masked.zarr/0/",
        9.366,
        [19400, 7703, 7703],
    ],
}
BLOCK = 128


class CT:
    def __init__(self, cache, code, *, offline=False, budget=1600):
        prefix, self.pitch, self.shape = VOLUMES[code]
        self.url = BUCKET + prefix
        self.folder = Path(cache) / code
        self.folder.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.remaining = budget
        self.block = lru_cache(maxsize=96)(self._read)

    def check_metadata(self):
        path = self.folder / ".zarray"
        if not path.exists() and not self.offline:
            save(path, download(self.url + ".zarray", 65536))
        z = json.loads(path.read_bytes())
        expected = {
            "order": "C",
            "dtype": "|u1",
            "chunks": [BLOCK] * 3,
            "shape": self.shape,
            "compressor": None,
            "fill_value": 0,
            "filters": None,
            "dimension_separator": "/",
            "zarr_format": 2,
        }
        if any(z[k] != v for k, v in expected.items()):
            raise ValueError("The native CT array has changed")

    def _path(self, idx):
        return self.folder / ("c" + "_".join(f"{i:03d}" for i in idx) + ".raw")

    def _store(self, idx):
        data = download(self.url + "/".join(map(str, idx)), BLOCK**3, sparse=True)
        if not data:
            if not hasattr(self, "sparse_checked"):
                self.check_metadata()
                self.sparse_checked = True
            save(self._path(idx).with_suffix(".zarrfill"), b"404, fill value 0")
            return
        if len(data) != BLOCK**3:
            raise ValueError(f"Wrong CT chunk size at {idx}")
        save(self._path(idx), data)

    def prepare(self, keys):
        missing = [
            k
            for k in sorted(set(keys))
            if not self._path(k).is_file()
            and not self._path(k).with_suffix(".zarrfill").is_file()
        ]
        if not missing:
            return
        if self.offline:
            raise FileNotFoundError(self._path(missing[0]))
        if len(missing) > self.remaining:
            raise ValueError(
                f"Need {len(missing)} additional CT blocks. Check the download budget."
            )
        self.remaining -= len(missing)
        print("Fetching", len(missing), "CT blocks of 2 MiB", flush=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(self._store, missing))

    def _read(self, idx):
        path = self._path(idx)
        if not path.is_file():
            self.prepare([idx])
        if not path.is_file() and path.with_suffix(".zarrfill").is_file():
            return np.zeros((BLOCK,) * 3, np.uint8)
        return np.fromfile(path, dtype=np.uint8).reshape((BLOCK,) * 3)

    def near(self, xyz, valid, margin=10):
        # Round down to a 16-voxel lattice for a cheap conservative cover.
        zyx = xyz[valid][:, ::-1]
        a = np.unique(np.floor(zyx / 16).astype(np.int32), axis=0) * 16
        keys = set()
        for s in itertools.product((-margin, 15 + margin), repeat=3):
            raw = np.clip(a + s, 0, np.array(self.shape) - 1) // BLOCK
            keys.update(map(tuple, np.unique(raw, axis=0)))
        self.prepare(keys)

    def _groups(self, zyx):
        keys = zyx // BLOCK
        flat = (keys[:, 0] * 1024 + keys[:, 1]) * 1024 + keys[:, 2]
        order = np.argsort(flat, kind="stable")
        sorted_keys = flat[order]
        edges = np.r_[0, np.flatnonzero(np.diff(sorted_keys)) + 1, len(flat)]
        for i, j in itertools.pairwise(edges):
            ids = order[i:j]
            yield ids, self.block(tuple(keys[ids[0]]))

    def sample(self, xyz):
        """Trilinear samples, including interpolants crossing chunk boundaries."""
        points = xyz.reshape(-1, 3)[:, ::-1]
        if (
            not np.all(np.isfinite(points))
            or np.any(points < 0)
            or np.any(points >= np.array(self.shape) - 1)
        ):
            raise ValueError("Sampling outside CT")
        if not len(points):
            return np.empty(xyz.shape[:-1], np.float32)
        lo = np.floor(points).astype(np.int32)
        local = points - (lo // BLOCK * BLOCK)
        inside = (local < BLOCK - 1).all(-1)
        result = np.zeros(len(points), np.float32)
        for ids, array in self._groups(lo):
            u = ids[inside[ids]]
            if u.size:
                result[u] = nd.map_coordinates(
                    array, local[u].T, order=1, output=np.float32
                )
        if not inside.all():
            border = points[~inside]
            lower = lo[~inside]
            ans = np.zeros(len(lower), np.float32)
            for bit in itertools.product((0, 1), repeat=3):
                pos = lower + bit
                w = (1.0 - np.abs(border - pos)).prod(1)
                for ids, array in self._groups(pos):
                    ans[ids] += w[ids] * array[tuple((pos[ids] % BLOCK).T)]
            result[~inside] = ans
        return result.reshape(xyz.shape[:-1])

    def axial(self, z, y, x, height, width):
        """Return the unmodified axial plane in voxel indexing, no interpolation."""
        if (
            min(z, y, x) < 0
            or z >= self.shape[0]
            or y + height > self.shape[1]
            or x + width > self.shape[2]
        ):
            raise ValueError("Section lies outside CT")
        out = np.empty((height, width), np.uint8)
        keys = list(
            itertools.product(
                [z // BLOCK],
                range(y // BLOCK, (y + height - 1) // BLOCK + 1),
                range(x // BLOCK, (x + width - 1) // BLOCK + 1),
            )
        )
        self.prepare(keys)
        for key in keys:
            a, b, c = key
            oy, ox = b * BLOCK, c * BLOCK
            y0, y1 = max(y, oy), min(y + height, oy + BLOCK)
            x0, x1 = max(x, ox), min(x + width, ox + BLOCK)
            out[y0 - y : y1 - y, x0 - x : x1 - x] = self.block((a, b, c))[
                z % BLOCK, y0 - oy : y1 - oy, x0 - ox : x1 - ox
            ]
        return out

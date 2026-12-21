"""Nearest local triangle residuals for training only. No benchmark scoring."""

import ctypes as ct
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

SOURCE = Path(__file__).with_suffix(".rs")


def binary():
    tag = hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:16]
    ext = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
    return SOURCE.with_name("_distance_" + tag + ext)


@lru_cache(maxsize=1)
def native():
    if not binary().is_file():
        raise RuntimeError(
            "Run python -m experiments.distance before generating examples"
        )
    lib = ct.CDLL(str(binary()))

    def ptr(t):
        return np.ctypeslib.ndpointer(dtype=t, flags="C_CONTIGUOUS, ALIGNED")

    real = ptr(np.float64)
    lib.distance.argtypes = [
        real,
        real,
        ct.c_size_t,
        real,
        ptr(np.uint8),
        ct.c_size_t,
        ct.c_size_t,
        ptr(np.int32),
        real,
    ]
    lib.distance.restype = None
    return lib


def error(p, n, s, q, v):
    """Measure normal and tangent displacement from p[s] to the local mesh q[v]."""
    if (
        s.dtype != bool
        or v.dtype != bool
        or v.ndim != 2
        or s.ndim != 2
        or not s.any()
        or not v.any()
    ):
        raise ValueError("Expected nonempty masks")
    if p.shape != n.shape or p.shape != s.shape + (3,) or q.shape != v.shape + (3,):
        raise ValueError("Invalid coordinate arrays")
    if min(v.shape) < 2 or v.size >= 2**31:
        raise ValueError("Surface index outside supported range")
    a = np.require(p[s], dtype="d", requirements=["C", "A"])
    normal = np.require(n[s], dtype="d", requirements=["C", "A"])
    active = np.require(v, dtype="u1", requirements=["C", "A"])
    mesh = np.require(q, dtype="d", requirements=["C", "A"])
    ids = np.flatnonzero(v.ravel())[cKDTree(mesh[v]).query(a)[1]].astype("i")
    out = np.zeros((len(a), 2), "d")
    native().distance(a, normal, len(a), mesh, active, *v.shape, ids, out)
    return out[:, 0], out[:, 1]


if __name__ == "__main__":
    compiler = shutil.which("rustc")
    if not compiler:
        raise RuntimeError("Install stable Rust")
    dest = binary()
    with tempfile.TemporaryDirectory(dir=SOURCE.parent) as scratch:
        tmp = Path(scratch) / dest.name
        subprocess.run(
            [
                compiler,
                "--edition=2021",
                "--crate-type=cdylib",
                "-C",
                "opt-level=3",
                str(SOURCE),
                "-o",
                str(tmp),
            ],
            check=True,
        )
        os.replace(tmp, dest)
    print(dest.name)

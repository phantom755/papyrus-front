"""Small offline tests of projection, selection and reporting code."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from scipy import ndimage as nd

from experiments.ct import CT
from experiments.distance import error
from experiments.examples import TRAIN, VALIDATE, partial, records
from experiments.gallery import SEQUENCES
from experiments.predict import GROUPS, WEIGHTS
from experiments.score import method_metrics
from experiments.sections import crossings
from experiments.tables import aggregate, displacement

ROOT = Path(__file__).resolve().parents[1]


def test_locked_sources():
    path = ROOT / "experiments" / "lock.json"
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    assert (
        hashlib.sha256(raw).hexdigest()
        == "6533b5b21b6cf602589499e91e86ba703623e6f41c7204932cb51806d8fe0253"
    )
    meta = json.loads(raw)
    for name, expected in meta["files_sha256"].items():
        content = (ROOT / name).read_bytes()
        if name.endswith(".safetensors"):
            assert expected == WEIGHTS
        else:
            content = content.replace(b"\r\n", b"\n")
        if name == "papyrus_front/field.py":
            # The only post-lock difference in these sources initializes the
            # two native buffers with zeros. Verify both the release and lock.
            assert (
                hashlib.sha256(content).hexdigest()
                == "e2976e3c69669ea689df23a8793c447676a3d7c36ccd1d5da3f3834db2e59b5a"
            )
            content = content.replace(
                b"self._data = np.zeros(", b"self._data = np.empty("
            )
            content = content.replace(
                b"out = np.zeros((*p.shape", b"out = np.empty((*p.shape"
            )
        assert hashlib.sha256(content).hexdigest() == expected, name


def test_split_and_masks():
    a = [set(x) for x in (TRAIN, VALIDATE, GROUPS["development"], GROUPS["held"])]
    assert len(set.union(*a)) == sum(map(len, a))
    assert len(set(records())) == 180
    t = np.ones((256, 256, 3), "f")
    for num, i, _ in records():
        q, k, s = partial(t, num, i)
        assert not np.any(k & s) and k.any() and s.any()
        assert np.all(q[~k] == -1) and np.all(q[k] == 1)


def test_label_on_plane_and_tangential_miss():
    r, c = np.mgrid[:8, :8]
    p = np.stack((c, r, r * 0), axis=-1).astype("d")
    n = p * 0
    n[:, :, 2] = 1
    s = np.ones(r.shape, bool)
    surface = p + 3 * n
    p[2, 0, 0] = -7
    e, lat = error(p, n, s, surface, s)
    np.testing.assert_allclose(e, 3)
    assert np.count_nonzero(lat > 3) == 1
    z = {"covered": lat.reshape(s.shape) <= 3, "error": e.reshape(s.shape)}
    result = method_metrics(z, s)
    assert result["within2"] == 0
    assert result["coverage"] == result["within6"] == 63 / 64


def test_triangle_intersection_and_empty_section():
    r, c = np.mgrid[:8, :13]
    q = np.stack((c * 4.0, r * 5.0, 10 + r), axis=2)
    xy, uv = crossings(q, 13)
    assert len(xy) > 0
    np.testing.assert_allclose(xy[:, :, 1], 15.0)
    np.testing.assert_allclose(uv[:, :, 1], 3.0)
    np.testing.assert_allclose(xy[:, :, 0], uv[:, :, 0] * 4)
    assert len(crossings(q, 30)[0]) == 0


def test_sample_multi_block(tmp_path):
    x = CT(tmp_path, "0139", offline=True)
    # Local analytic ramp centered on a corner shared by eight chunks.
    small = np.zeros((14,) * 3, np.uint8)
    a, b, c = np.indices(small.shape)
    small[:] = a + 3 * b + 9 * c
    for idx in np.ndindex(2, 2, 2):
        tile = np.zeros((128,) * 3, np.uint8)
        tile[tuple(slice(0, 7) if i else slice(-7, None) for i in idx)] = small[
            tuple(slice(7, None) if i else slice(0, 7) for i in idx)
        ]
        tile.tofile(x._path(idx))
    points = np.random.default_rng(8).uniform(121.0, 133.0, size=(300, 3))
    truth = nd.map_coordinates(
        small, points[:, ::-1].T - 121, order=1, output=np.float32
    )
    np.testing.assert_allclose(x.sample(points), truth, atol=3e-5)
    np.testing.assert_array_equal(x.axial(126, 121, 121, 14, 14), small[5])
    with pytest.raises(FileNotFoundError):
        x.prepare([(8, 10, 2)])
    with pytest.raises(ValueError):
        x.sample(np.array([[-1.0, 2.0, 1.0]]))


def test_ct_missing_and_error(tmp_path, monkeypatch):
    import experiments.ct as source

    x = CT(tmp_path, "0139", budget=1)
    monkeypatch.setattr(x, "check_metadata", lambda: None)
    monkeypatch.setattr(source, "download", lambda *a, **k: b"")
    assert not x.block((3, 3, 3)).any()
    with pytest.raises(ValueError, match="budget"):
        x.prepare([(4, 4, 4)])
    y = CT(tmp_path, "0841")

    def bad(*args, **kw):
        raise OSError("response failed")

    monkeypatch.setattr(source, "download", bad)
    with pytest.raises(OSError, match="response failed"):
        y.prepare([(1, 1, 1)])
    assert not tuple(y.folder.iterdir())


def test_strict_failure_and_equal_case_weights():
    rows = [
        {
            "front_score": a,
            "front_wrong": b,
            "front_p50": 1.2,
            "front_coverage": 0.72,
            "front_seconds": 1.0,
            "cells": n,
        }
        for a, b, n in [(99, 10, 11), (61, 10.01, 102400)]
    ]
    m = aggregate(rows, "demo", "front")
    assert m["mean_score"] == 80.0
    assert m["fail10"] == 1 and m["front_losses"] == 0


@pytest.mark.parametrize("key", SEQUENCES)
def test_gallery_dimensions(key):
    folder = ROOT / "gallery"
    catalog = (folder / "catalog.js").read_text(encoding="utf-8")
    entries = json.loads(catalog.split("=", 1)[1].strip().rstrip(";"))
    (row,) = [item for item in entries if item["id"] == key]
    w, h = row["pixels"]
    for suffix, size in (
        ("-surfaces.jpg", (w * 2, h * 2)),
        ("-sections.png", (640, 800)),
    ):
        with Image.open(folder / (key + suffix)) as image:
            assert image.size == size
            image.verify()
    for view in row["sections"]:
        for channels in view["paths"].values():
            assert len(channels["uv"]) == len(channels["xy"])
            assert np.isfinite(np.asarray(channels["xy"])).all()


def test_movement_is_in_chart_space():
    # Extra row of overhang and one invalid point in the corrected output.
    q = np.zeros((2, 3, 3))
    q[0, :, :] = 100
    q[1, :, 1] = [1, 3, -1]
    forecast = {
        "geometric": np.zeros_like(q),
        "front": q,
        "requested": np.array([[0, 0, 0], [1, 1, 1]], bool),
        "front_valid": np.array([[1, 1, 1], [1, 1, 0]], bool),
        "geometric_valid": np.ones((2, 3), bool),
    }
    reference = {"s": np.ones((1, 3), bool)}
    errors = {
        "front_covered": np.array([[1, 0, 1]], bool),
        "geometric_covered": np.array([[1, 1, 1]], bool),
        "front_error": np.array([[-1.0, np.nan, -2.0]]),
        "geometric_error": np.array([[-3.0, 2.0, 5.0]]),
    }
    result = displacement(forecast, reference, errors)
    assert result["both_valid"] == 2
    assert result["movement_p50"] == 2
    assert result["front_signed_median"] == -1.5
    assert result["geometric_signed_median"] == 2
    errors["front_covered"][0, 1] = True
    with pytest.raises(ValueError, match="Nonfinite"):
        displacement(forecast, reference, errors)

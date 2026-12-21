"""Coordinate order, edge padding and bounded I/O of the native sampler."""

import json

import numpy as np
import pytest
from numcodecs import Blosc

from papyrus_front import open_data
from papyrus_front.field import TILE, TILE_BYTES, Field, binary_tile


@pytest.mark.parametrize("value", [1, 255, True])
def test_oriented_profile_across_partial_tile(value):
    volume = np.zeros((211, 39, 42), dtype=bool if value is True else np.uint8)
    volume[[188, 201]] = value
    with Field(volume, workers=2) as m7:
        p = np.array([[20, 18, 192], [20, 18, 192]], np.float64)
        n = np.array([[0, 0, 1], [0, 0, -1]])
        out = m7.profiles(p, n)
        assert np.flatnonzero(out[0]).tolist() == [28, 41]
        np.testing.assert_array_equal(out[0], out[1, ::-1])
        assert out.max() == 1
        assert set(m7.tiles) == {(0, 0, 0), (1, 0, 0)}
        assert m7.packed_bytes == 2 * TILE_BYTES
        m7.profiles(p, n)
        assert len(m7.tiles) == 2


def test_normal_sign_and_offset():
    a = np.zeros((70, 70, 70), "u1")
    a[31:34] = 1
    with Field(a) as field:
        p = [[30, 30, 31], [30, 30, 31]]
        n = np.array([[0, 0, 1], [0, 0, -1]])
        direction, delta, confidence = field.estimate(p, n)
        np.testing.assert_allclose(direction, n, atol=1e-5)
        assert 0.4 < delta[0, 0] < 1.1
        np.testing.assert_allclose(delta[0], -delta[1], atol=1e-5)
        assert np.all((confidence > 0.4) & (confidence <= 1.0))


def test_xyz_tiles_use_zyx_loader():
    calls = []

    def fetch(key, extent):
        calls.append((key, extent))
        return np.zeros(extent, "u1")

    with Field.from_tiles((35, 230, 500), fetch) as source:
        source.estimate([[433, 215, 21]], [[1, 0, 0]])
        assert calls == [((0, 1, 2), (35, 38, 116))]


def test_eight_way_corner_and_cap():
    def fetch(key, extent):
        return np.full(extent, (sum(key) % 2), dtype="u1")

    shape = (221,) * 3
    with Field.from_tiles(shape, fetch, max_tiles=7) as m7:
        with pytest.raises(MemoryError, match="8 tiles"):
            m7.profiles([[192] * 3], [[0, 0, 1]])
        assert not m7.tiles
    with Field.from_tiles(shape, fetch, max_tiles=8) as m7:
        m7.profiles([[192] * 3], [[0, 0, 1]])
        assert len(set(m7.tiles)) == 8


def test_zero_outside_real_volume():
    with Field(np.ones((38, 40, 44), np.uint8)) as m7:
        a = m7.profiles([[20, 20, 18]], [[0, 0, 1]])
        assert np.flatnonzero(a[0]).tolist() == list(range(14, 52))
        assert m7.profiles(np.empty((0, 3)), np.empty((0, 3))).shape == (0, 65)
    with pytest.raises(RuntimeError, match="closed"):
        m7.estimate([[0, 0, 0]], [[1, 0, 0]])
    with pytest.raises(RuntimeError), m7:
        pass


@pytest.mark.parametrize("values", [[1, 2], [1, 255], [0, 0.5], [-1, 0]])
def test_nonbinary_rejected(values):
    a = np.array(values).reshape(1, 1, 2)
    if min(values) >= 0 and max(values) >= 2:
        a = a.astype("u1")
    with pytest.raises(ValueError):
        binary_tile(a, a.shape)


@pytest.mark.parametrize(
    "params", [{"workers": 0}, {"max_tiles": 0}, {"max_tiles": 8193}, {"workers": 17}]
)
def test_invalid_limits(params):
    with pytest.raises(ValueError):
        Field(np.zeros((8, 8, 8)), **params)


def test_reject_bad_coordinates():
    with Field(np.zeros((8, 8, 8), "u1")) as src:
        for p, n in [
            ([[np.nan, 0, 0]], [[1, 0, 0]]),
            ([[0, 0, 0]], [[1, 1, 1]]),
            ([[0, 0]], [[1, 0]]),
        ]:
            with pytest.raises(ValueError):
                src.estimate(p, n)
        with pytest.raises(ValueError):
            src.estimate([[0, 0, 0]], [[0, 0, 1]], r=13)
    with pytest.raises(ValueError):
        Field(np.zeros((3, 4), "u1"))


def test_fake_cache_and_offline_replay(tmp_path, monkeypatch):
    calls = []
    meta = {
        "shape": [60, 61, 62],
        "chunks": [192] * 3,
        "dtype": "|u1",
        "compressor": {"id": "blosc"},
        "order": "C",
        "zarr_format": 2,
        "filters": None,
        "fill_value": 0,
        "dimension_separator": "/",
    }

    def stub(url, limit, *, sparse=False):
        calls.append(url)
        if url.endswith(".zarray"):
            return json.dumps(meta).encode()
        assert sparse and limit >= TILE**3
        return Blosc(cname="zstd", clevel=1).encode(np.zeros((TILE,) * 3, np.uint8))

    monkeypatch.setattr(open_data, "download", stub)
    for offline in (False, True):
        with open_data.public_field("0139", tmp_path, offline=offline) as field:
            out = field.profiles([[10, 30, 20]], [[0, 0, 1]])
            assert not out.any()
    assert len(calls) == 2 and calls[-1].endswith("/0/0/0/0")
    with pytest.raises(FileNotFoundError):
        open_data.public_field("1447", tmp_path, offline=True)
    with pytest.raises(ValueError):
        open_data.public_field("../", tmp_path)
    with pytest.raises(ValueError):
        open_data.decode(b"cut", (1, 1, 1))
    assert open_data.decode(b"", (2, 3, 4)).shape == (2, 3, 4)

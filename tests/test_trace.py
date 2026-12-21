"""Analytic plane, cylinder, masking, rotations and model invariants."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
import torch

from papyrus_front.correction import DEFAULT, Corrector
from papyrus_front.field import Field
from papyrus_front.model import invert
from papyrus_front.trace import extend, solve


def sheet(h=14, w=12):
    r, c = np.mgrid[:h, :w]
    return np.stack((75 + 5 * c, 70 + 5 * r, np.full_like(r, 60)), axis=-1).astype("f")


@pytest.fixture(scope="module")
def field():
    a = np.zeros((125, 220, 235), "u1")
    a[[48, 60, 72]] = 1
    with Field(a) as f:
        yield f


@pytest.fixture(scope="module")
def correction():
    torch.set_num_threads(2)
    return Corrector()


@pytest.mark.parametrize(
    "side,offset",
    [
        ("left", (0, 8)),
        ("right", (0, 0)),
        ("top", (8, 0)),
        ("bottom", (0, 0)),
    ],
)
def test_plane_all_edges(field, side, offset):
    seed = sheet()
    out = extend(field, seed, 8, side=side, pitch=5.0, overhang=False)
    # The solve canvas includes the blank area reserved by extend.
    assert out.source_origin == (0, 0)
    r, c = offset
    rows, cols = out.valid.shape
    expected = sheet(rows, cols) - np.array([5 * c, 5 * r, 0])
    np.testing.assert_allclose(out.xyz, expected, atol=0.003)
    np.testing.assert_array_equal(out.xyz[out.known], seed.reshape(-1, 3))
    np.testing.assert_array_equal(out.added, out.requested)
    assert out.valid.all() and np.isnan(out.support).all()


@pytest.mark.parametrize("side", ["left", "right", "top", "bottom"])
def test_overhang_maps_to_input_origin(field, side):
    seed = sheet()
    out = extend(field, seed, 10, side=side, pitch=5.0)
    r, c = out.source_origin
    r += 10 * (side == "top")
    c += 10 * (side == "left")
    h, w = seed.shape[:2]
    np.testing.assert_array_equal(out.xyz[r : r + h, c : c + w], seed)
    assert not np.any(out.known & out.requested)
    assert np.all(out.valid[out.requested])
    assert np.count_nonzero(out.added & ~out.requested) > 0
    assert (out.xyz[~out.valid] == -1).all()


def test_cylinder():
    # A radius-100 cylinder around y, including a parallel sheet at radius 86.
    z, x = np.ogrid[:265, :265]
    radii = np.hypot(z - 130, x - 130)
    shell = (np.abs(radii - 100) < 0.8) | (np.abs(radii - 86) < 0.8)
    volume = np.broadcast_to(shell[:, None, :], (265, 120, 265))
    r, c = np.mgrid[:16, :9]
    t = (c - 4) * 0.05
    seed = np.stack(
        (130 + 100 * np.sin(t), 20 + 5 * r, 130 + 100 * np.cos(t)), axis=-1
    ).astype("f")
    with Field(volume) as m7:
        out = extend(m7, seed, 17, overhang=False, pitch=5.0)
    p = out.xyz[out.added]
    assert out.valid.all()
    assert p[:, 0].max() > 208
    assert np.max(abs(np.hypot(p[:, 0] - 130, p[:, 2] - 130) - 100)) < 2.0


def test_frame_and_hidden_values(field, correction):
    p = sheet(19, 20)
    region = np.zeros(p.shape[:2], bool)
    region[5:14, 4:15] = True
    exact = solve(field, p, ~region, region, pitch=5)
    np.testing.assert_allclose(exact.xyz, p, atol=0.004)
    assert exact.valid.all()
    a = p.copy()
    a[region] = np.nan
    first = solve(field, a, ~region, region, pitch=5, corrector=correction)
    a[region] = [1234, -999, 71]
    second = solve(field, a, ~region, region, pitch=5, corrector=correction)
    np.testing.assert_array_equal(first.xyz, second.xyz)
    np.testing.assert_array_equal(first.xyz[~region], p[~region])
    assert np.isnan(first.support[~region]).all()
    prob = first.support[region]
    assert np.isfinite(prob).all() and np.all((prob >= 0) & (prob <= 1))
    assert first.valid.all()


def test_partial_frame_preserves_unrequested_blanks(field):
    p = sheet(24, 24)
    s = np.zeros((24, 24), bool)
    s[5:19, 5:19] = True
    k = ~s
    k[:5, :] = False
    k[-5:, :] = False
    p[~k] = np.nan
    out = solve(field, p, k, s, pitch=5.0)
    np.testing.assert_array_equal(out.valid, k | s)
    delta = out.xyz[s] - sheet(24, 24)[s]
    np.testing.assert_allclose(delta[:, [0, 2]], 0, atol=0.001)
    # Unconstrained outer rows contract in-plane during Laplacian relaxation.
    assert np.max(np.abs(delta[:, 1])) < out.pitch / 2
    assert np.median(np.abs(delta[:, 1])) < 0.01
    assert (out.xyz[~out.valid] == -1).all()


def test_incomplete_frame_interpolates_short_seed_gap(field):
    p = sheet(24, 24)
    s = np.zeros((24, 24), bool)
    s[5:19, 5:19] = True
    k = ~s
    k[10:13, :5] = False
    k[12:15, 19:] = False
    out = solve(field, p, k, s, pitch=5.0)
    delta = out.xyz[s] - p[s]
    np.testing.assert_allclose(delta[:, 2], 0, atol=0.001)
    assert np.max(np.linalg.norm(delta, axis=1)) < out.pitch / 2
    assert np.median(np.linalg.norm(delta, axis=1)) < 0.01
    np.testing.assert_array_equal(out.valid, k | s)


def test_out_of_bounds_is_absent(field):
    out = extend(field, sheet(), 20, side="left", pitch=5, overhang=False)
    lost = out.requested & ~out.valid
    assert lost.any() and (out.xyz[lost] == -1).all()
    np.testing.assert_array_equal(out.xyz[out.known], sheet().reshape(-1, 3))


@pytest.mark.parametrize(
    "kind",
    [
        "empty",
        "overlap",
        "bad_shape",
        "bad_mask",
        "bad_pitch",
        "degenerate",
        "far",
        "not_rect",
        "none_known",
        "integer",
        "flat",
        "negative",
        "thin",
        "nan",
    ],
)
def test_invalid_input(field, kind):
    p = sheet()
    k = np.zeros(p.shape[:2], bool)
    k[:, :6] = True
    s = ~k
    pitch = 5.0
    if kind == "empty":
        s[:] = False
    if kind == "overlap":
        s[0, 0] = True
    if kind == "bad_shape":
        s = s[:3]
    if kind == "bad_mask":
        s = s.astype(int)
    if kind == "bad_pitch":
        pitch = 19.9
    if kind == "degenerate":
        p[:] = 1
    if kind == "far":
        p[3, 0] = 1.0e6
    if kind == "not_rect":
        s[0, -1] = False
    if kind == "none_known":
        k[:] = False
    if kind == "integer":
        p = p.astype(int)
    if kind == "flat":
        p[..., 0] = p[..., 1] + p[..., 0] - 80
        p[..., 1] = 70
    if kind == "negative":
        p[0, 0] = -1
    if kind == "thin":
        k[:, 2:] = False
        s = ~k
    if kind == "nan":
        p[0, 1] = np.nan
    with pytest.raises((ValueError, TypeError)):
        solve(field, p, k, s, pitch=pitch)


def test_model_checkpoint_and_inverse(correction):
    manifest = json.loads(
        (Path(__file__).parents[1] / "experiments" / "lock.json").read_text()
    )
    assert (
        hashlib.sha256(DEFAULT.read_bytes()).hexdigest()
        == manifest["files_sha256"]["papyrus_front/front.safetensors"]
    )
    assert sum(p.numel() for p in correction.network.parameters()) == 327225
    assert not correction.network.training
    x = np.random.default_rng(123).normal(size=(40, 8, 8)).astype("f")
    np.testing.assert_array_equal(invert(invert(x)), x)
    with pytest.raises(ValueError):
        Corrector(views=3)


def test_large_tiled_prediction(correction):
    x = np.zeros((40, 7, 519), np.float32)
    shift, support = correction.predict(x)
    assert shift.shape == support.shape == (7, 519)
    assert np.max(abs(shift)) <= 16 and np.isfinite(support).all()
    assert np.all((support >= 0) & (support <= 1))

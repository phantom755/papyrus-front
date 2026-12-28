"""Ordered sheet search on a regular grid of normal profiles.

Input is the local surface field only. There is no reference geometry in this
module. Reported confidence is a ranking score, not a calibrated probability.
"""
from dataclasses import dataclass
import numpy as np
from scipy import ndimage as ndi

from .baseline import oriented, point_peaks, refine_peak


@dataclass(frozen=True)
class Settings:
    ray_sigma: float = .88
    spatial_sigma: float = .46
    source_weight: float = .058
    skip_weight: float = .32
    spacing_weight: float = .21
    slope_price: float = .19
    cut_price: float = 1.38
    agreement: float = .90
    smooth_sigma: float = 1.28
    bias: float = .48


@dataclass
class Prediction:
    distance: np.ndarray
    confidence: np.ndarray
    mode: np.ndarray
    local: np.ndarray
    support: np.ndarray
    spacing: float


def _measurement(f, cfg):
    # Pad at either end to disallow evidence from wrapping around the depth axis.
    b = ndi.gaussian_filter(f, (cfg.spatial_sigma, cfg.spatial_sigma, cfg.ray_sigma), mode="nearest")
    a = np.pad(b, ((0, 0), (0, 0), (3, 3)), mode="edge")
    evidence = 1.13*b - .235*(a[..., 6:] + a[..., :-6])
    return b, evidence


def _step(past, starts, ends, values, integral, spacing, cfg):
    """Minimize over the preceding sheet, with no peak-order inversions.

    Endpoints within three voxels of a proposed sheet belong to that sheet.
    Integrate intervening surface evidence to penalize skipping a distinct peak.
    A wide gap alone incurs only a soft penalty. Missing peaks are possible.
    """
    cost = np.full((*past.shape[:2], len(ends)), np.inf, "f4")
    origin = int(starts[0])
    for gap in range(5, int(ends[-1]) - origin + 1):
        left = max(origin, int(ends[0])-gap)
        right = min(int(starts[-1]), int(ends[-1])-gap) + 1
        if right <= left:
            continue
        a = slice(left-origin, right-origin)
        b = slice(left+gap-int(ends[0]), right+gap-int(ends[0]))
        prior = cfg.spacing_weight * min(4.4, (np.log(gap / spacing)/.64)**2)
        v = past[..., a] + np.float32(prior)
        if gap > 7 and cfg.skip_weight:
            v += cfg.skip_weight * (integral[..., left+gap-4:right+gap-4]
                                     - integral[..., left+3:right+3])
        np.minimum(cost[..., b], v, out=cost[..., b])
    return cost - values[..., int(ends[0]):int(ends[-1])+1]


def _transition(prev, prices, cap):
    """Exact truncated absolute disparity transform in linear time per line."""
    base = prev.min(-1, keepdims=True)
    u = np.minimum.accumulate(prev-prices, axis=-1) + prices
    v = np.minimum.accumulate((prev+prices)[:, ::-1], axis=-1)[:, ::-1] - prices
    return np.minimum(np.minimum(u, v)-base, cap)


def aggregate(cost, slope=.19, cap=1.38, weight=.9):
    """Combine path messages from the four cardinal directions."""
    total = cost.copy()
    prices = np.arange(cost.shape[-1], dtype="f4") * slope
    for axis in (0, 1):
        for sign in (1, -1):
            source = np.swapaxes(cost, 0, axis)[::sign]
            output = np.swapaxes(total, 0, axis)[::sign]
            previous = source[0]
            for r in range(1, len(source)):
                msg = _transition(previous, prices, cap)
                output[r] += weight*msg
                previous = source[r] + msg
    return total


def _smooth(z, sigma, support, rounds=2):
    if sigma <= 0:
        return z.copy()
    # The displacement surface can change rapidly on a fold. Bound the influence
    # of an alternative depth hypothesis before applying local smoothing.
    anchor = z
    base = .22 + .78*np.clip(support, 0., 1.)
    for _ in range(rounds):
        mu = ndi.gaussian_filter(z, sigma, mode="nearest")
        w = base / (1. + ((anchor-mu)/3.5)**2)
        z = ndi.gaussian_filter(anchor*w, sigma, mode="nearest") / np.maximum(
            1e-5, ndi.gaussian_filter(w, sigma, mode="nearest"))
    return z


def solve(field, sign=1, steps=1, cfg=Settings()):
    """Estimate positive displacement on the requested side in native voxels.

    field[..., mid+d] corresponds to p+d*n. sign multiplies n, never the
    returned distance. Values must be uint8, levels 0..255, at unit pitch.
    """
    if field.dtype != np.uint8 or field.shape[-1] < 49:
        raise ValueError("Expected uint8 M7 profiles with at least 24 voxels on either side")
    if steps not in (1, 2):
        raise ValueError("Only one or two steps are supported")
    f = oriented(field, sign)
    mid = f.shape[2]//2
    first = point_peaks(f, 1)
    usable = first[np.isfinite(first)]
    spacing = float(np.clip(np.median(usable), 10., 21.)) if len(usable) else 14.
    b, values = _measurement(f, cfg)
    integral = np.cumsum(b, axis=2)
    # Latitude around the measured origin accounts for registration offsets.
    start = np.arange(mid-5, mid+6)
    end = np.arange(mid+2, 2*mid-2 if steps == 1 else 2*mid-7)
    prior = (cfg.source_weight*(start-mid)**2).astype("f4")
    cost = prior - values[..., mid-5:mid+6]
    cost = _step(cost, start, end, values, integral, spacing, cfg)
    if steps == 2:
        start, end = end, np.arange(mid+7, 2*mid-2)
        cost = _step(cost, start, end, values, integral, spacing, cfg)
    if not np.isfinite(cost).all():
        raise ValueError("Impossible depth range")
    total = aggregate(cost, cfg.slope_price, cfg.cut_price, cfg.agreement)
    k = total.argmin(-1)
    best = np.take_along_axis(total, k[..., None], axis=2)[..., 0]
    alt = np.where(np.abs(np.arange(len(end), dtype="i2")-k[..., None]) >= 5,
                   total, np.inf).min(-1)
    discrim = np.clip(alt-best, 0., 6.)
    mode = refine_peak(-total, k) + np.float32(end[0]-mid)
    mode = np.where((k == 0) | (k == len(end)-1), end[k]-mid, mode).astype("f4")
    support = np.take_along_axis(b, end[k][..., None], axis=2)[..., 0]
    local = (end[cost.argmin(-1)] - mid).astype("f4")
    distance = _smooth(mode, cfg.smooth_sigma, support) - cfg.bias
    confidence = (.18+.82*support) * (1-np.exp(-discrim/1.8))
    return Prediction(distance.astype("f4"), confidence.astype("f4"),
                      mode, local, support, spacing)

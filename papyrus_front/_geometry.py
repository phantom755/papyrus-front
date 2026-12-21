"""Move an edge through an oriented surface field without fitting a global spiral."""

from dataclasses import dataclass

import numpy as np
from scipy import ndimage as nd
from scipy.linalg import solve_banded
from scipy.spatial import cKDTree

PITCH = 5.07


def unit(v):
    return v / np.maximum(0.0001, np.linalg.norm(v, axis=-1, keepdims=True))


def dot(a, b):
    return np.sum(a * b, axis=-1, keepdims=True)


def tangent(v, normal):
    return v - dot(v, normal) * normal


def smooth(x, scale):
    return nd.gaussian_filter1d(x, scale, axis=0, mode="nearest")


def grad(x, scale):
    return np.gradient(smooth(x, scale), axis=0)


def mix_direction(x, weight):
    return unit(x + (smooth(x, 2.5) - x) * weight)


def bounds(mask):
    roi = nd.find_objects(mask.astype(np.uint8))
    if not roi:
        raise ValueError("Empty region")
    return roi[0]


def normals(xyz, valid, scale=1.8):
    """Oriented normals of a masked Gaussian fit, in row cross column order."""
    weight = nd.gaussian_filter(valid.astype(np.float32), scale)
    num = nd.gaussian_filter(np.where(valid[..., None], xyz, 0.0), (scale, scale, 0))
    surface = num / np.maximum(0.0001, weight[..., None])
    return unit(np.cross(*np.gradient(surface, axis=(0, 1))))


@dataclass(frozen=True)
class Calibration:
    shift: float
    spread: float
    fraction: float

    def as_array(self):
        return np.array([self.shift, self.spread, self.fraction])


def calibrate(field, xyz, known):
    """Estimate the local signed offset of the annotated layer from the mask."""
    rr, cc = np.where(nd.binary_erosion(known))
    stride = max(1, len(rr) // 3000)
    r, c = rr[::stride], cc[::stride]
    if len(r) < 80:
        return Calibration(0.0, 0.0, 0.0)
    along = xyz[r + 1, c] - xyz[r - 1, c]
    across = xyz[r, c + 1] - xyz[r, c - 1]
    _, z, support = field.estimate(xyz[r, c], unit(np.cross(along, across)))
    keep = (support > 0.37) & (np.abs(z) < 2.45)
    if keep.sum() < 80:
        return Calibration(0.0, 0.0, 0.0)
    return Calibration(
        float(np.median(z[keep])),
        float(np.quantile(np.abs(z[keep]), 0.8)),
        float(keep.mean()),
    )


def _initial_frame(seed, margin, pitch):
    h = seed[:, -1]
    along = unit(grad(h, 1.1))
    forward = unit(smooth(h - seed[:, -min(4, seed.shape[1])], 1.1))
    normal = unit(np.cross(along, forward))
    if not margin:
        return h, forward, normal
    edge = min(5, len(h) - 1)
    before = unit(h[0] - h[edge])
    after = unit(h[-1] - h[-1 - edge])
    dist = np.arange(1, margin + 1, dtype=np.float32)[:, None] * pitch
    h = np.concatenate([h[0] + dist[::-1] * before, h, h[-1] + dist * after])
    pad = ((margin, margin), (0, 0))
    return h, np.pad(forward, pad, mode="edge"), np.pad(normal, pad, mode="edge")


def _guide(field, points, normal):
    # Adjacent layers supply direction when central support is weak. They
    # never pull the front toward their own depths.
    g, z, support = field.estimate(points, normal, 8.5, 5.1)
    probes = np.concatenate([points + 12.0 * normal, points - 12.0 * normal])
    tilted, _, w = field.estimate(probes, np.concatenate([normal, normal]), 11.0, 5.4)
    first, second = np.split(tilted * w, 2)
    g = unit((0.07 + support) * g + (1.0 - support) * (first + second))
    return g, z, support


def _system(length, weight):
    band = np.full((3, length), -weight, dtype=np.float32)
    band[1] = 1.0 + 2.0 * weight
    band[1, 0] = band[1, -1] = 1.0 + weight
    return band


def _fit(guess, edges, weight, band):
    """Minimize ||x-guess||² + weight ||D x - edges||² along the front."""
    origin = guess[len(guess) // 2]
    rhs = guess - origin
    rhs[:-1] -= weight * edges
    rhs[1:] += weight * edges
    return (
        solve_banded((1, 1), band, rhs, overwrite_b=True, check_finite=False) + origin
    )


def advance(field, seed, steps, *, offset, margin=0, pitch=PITCH):
    """Predict the next columns to the right of a dense row-major seed strip."""
    weight = 14.0
    h, forward, normal = _initial_frame(seed, margin, pitch)
    # Reproject to the unit sphere after constructing the padded frame.
    forward = unit(forward)
    result = np.empty((len(h), steps, 3), np.float32)
    confidence = np.empty((len(h), steps), np.float32)
    band = _system(len(h), weight)
    for j in range(steps):
        edge = unit(grad(h, 1.45))
        forward = unit(tangent(mix_direction(forward, 0.32), normal))
        forward = unit(forward)
        point = h + pitch * forward
        guide, displacement, trust = _guide(field, point + offset * normal, normal)
        gain = np.clip(trust * 2.45, 0.0, 1.0)
        oriented = unit(normal + np.maximum(gain, 0.66) * (guide - normal) * 1.22)
        current = unit(smooth(oriented, 1.45))
        observed = point + current * np.clip(gain * displacement, -2.7, 2.7)
        delta = observed - h
        guess = h + 0.48 * delta + 0.52 * smooth(delta, 1.45)

        # Project the transported edge into the new tangent plane. Prefer
        # an orthogonal grid when the local field is sufficiently stable.
        proposed = unit(tangent(forward, current))
        old_edge = unit(tangent(edge, current))
        orthogonal = unit(np.cross(proposed, current))
        across = unit(old_edge + 0.89 * (orthogonal - old_edge))
        across = unit(tangent(mix_direction(across, 0.26), current))
        desired = unit(across[:-1] + across[1:]) * pitch
        h = _fit(guess, desired, weight, band)
        h += 0.48 * current * np.clip(dot(observed - h, current), -2.0, 2.0)
        measured = unit(grad(h, 1.0))
        normal = unit(current - 0.72 * dot(current, measured) * measured)
        forward = unit(tangent(proposed, normal))
        forward = unit(tangent(smooth(forward, 12.0), normal))
        result[:, j] = h
        confidence[:, j] = trust[:, 0]
    return result, confidence


def _local_seed(p, known, y, x, depth=4):
    """Estimate short missing parts of a seed using a weighted local plane."""
    r, c = np.where(known)
    if len(r) < 25:
        return None
    obs = p[known]
    pos = np.stack((r, c), axis=-1)
    height = y.stop - y.start
    query = np.stack(
        [np.arange(y.start, y.stop), np.full(height, x.start - 1)], axis=-1
    )
    distance, ids = cKDTree(pos).query(query, min(len(pos), 64))
    if (distance[:, 0] > 14).mean() > 0.6:
        return None
    design = np.ones(ids.shape + (3,))
    design[:, :, 1:] = pos[ids] - query[:, None]
    weight = 1.0 / (6.0 + distance**2)
    xt = design.swapaxes(1, 2) * weight[:, None]
    coef = np.linalg.solve(xt @ design + np.diag([0.0, 0.0002, 0.0002]), xt @ obs[ids])
    strip = coef[:, None, 0] + coef[:, None, 2] * np.arange(1 - depth, 1)[:, None]
    width = min(x.start, depth)
    if width:
        sel = known[y, x.start - width : x.start]
        strip[:, -width:] = np.where(
            sel[..., None], p[y, x.start - width : x.start], strip[:, -width:]
        )
    return strip.astype(np.float32)


def _proposals(field, xyz, known, region, offset, pitch):
    for turns in range(4):
        p, k, s = [np.rot90(v, turns) for v in (xyz, known, region)]
        y, x = bounds(s)
        if not k[y, : x.start].any():
            continue
        if x.start >= 4 and k[y, x.start - 4 : x.start].all():
            strip = p[y, x.start - 4 : x.start]
        else:
            strip = _local_seed(p, k, y, x)
            if strip is None:
                continue
        steps = x.stop - x.start
        q, trust = advance(field, strip, steps, offset=offset, pitch=pitch)
        distance = np.broadcast_to(
            np.arange(1, steps + 1, dtype=np.float32), trust.shape
        )
        yield tuple(np.rot90(v, -turns) for v in (q, trust, distance))


def _combine(results):
    if not results:
        raise ValueError("No usable edge. Select a region next to denser known rows.")
    q, trust, d = [np.stack(items) for items in zip(*results)]
    weight = (d + 6) ** (-1.0)
    weight *= np.exp(-d / 40.0)
    prob = nd.gaussian_filter(trust, sigma=(0, 3.0, 3.0))
    weight *= np.clip(0.08 + prob, 0.08, 1.0) ** 1.9
    w = weight[..., None]
    result = (w * q).sum(0) / w.sum(0)
    for _ in range(3):
        robust = w / (1.0 + dot(q - result, q - result) / 16.0**2) ** 0.72
        result = (robust * q).sum(0) / robust.sum(0)
    return result


def bridge(field, xyz, known, region, cal, pitch=PITCH):
    """Reconcile independent fronts entering a rectangle from supported sides."""
    offset = 0.8 * np.clip(cal.shift, -1.9, 1.9) if cal.fraction > 0.25 else 0.0
    forecasts = list(_proposals(field, xyz, known, region, offset, pitch))
    x = xyz.copy()
    x[bounds(region)] = _combine(forecasts)
    v = known | region
    offset = 0.8 * np.clip(cal.shift, -1.8, 1.8) if cal.fraction > 0.25 else 0.0
    for _ in range(4):
        n = normals(x, v, 1.45)[region]
        g, z, c = field.estimate(x[region] + offset * n, n)
        update = (0.67 * z * np.clip(2.75 * c, 0.0, 1.0)) * g
        lap = np.zeros_like(x)
        for axis in (0, 1):
            a = x.swapaxes(0, axis)
            b = v.swapaxes(0, axis)
            good = b[:-1] & b[1:]
            force = np.where(good[..., None], np.diff(a, axis=0), 0.0)
            u = lap.swapaxes(0, axis)
            u[:-1] += force
            u[1:] -= force
        update += 0.125 * lap[region]
        x[region] += update
    return x

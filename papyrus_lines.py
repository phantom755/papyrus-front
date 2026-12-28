"""Papyrus Lines: find surfaces whose ink predictions contain lines of writing.

Text on a papyrus surface appears as parallel lines at a regular spacing (about 3-9 mm in Herculaneum hands).
Given an ink prediction map for each depth order of a surface (shape 2 x H x W, zeros outside the surface):
  1. Remove everything within EDGE px of the surface boundary or any gap (edge artifacts are the commonest false ink).
  2. Whole-surface FFT of each depth order; take the strongest peak with period PERIOD_MM (any angle), normalised by
     the median power on the same frequency ring: the line strength.
  3. Order specificity: ink appears in one depth order; strength(primary) - strength(other).
  4. Construction check: FFT of the surface mask itself. A line peak at the same angle (within ANGLE_TOL) whose period
     matches the mask's period or a harmonic (1/2, 1/3) within 6% is flagged as a likely seam artifact.
Usage: python papyrus_lines.py <maps folder with *-rect.npy> <out.csv> [--um 9.362]
"""
import csv
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

EDGE = 48
PERIOD_MM = (3.0, 9.0)
SEAM = 8.0  # normalised mask power at the line frequency or a sub-harmonic: seam artifact


def line_peak(d, m, um):
    n = 1 << int(np.ceil(np.log2(max(d.shape))))
    a = np.zeros((n, n), "f4")
    a[: d.shape[0], : d.shape[1]] = np.where(m, d - d[m].mean(), 0)
    p = np.abs(np.fft.fftshift(np.fft.rfft2(a), axes=0)) ** 2
    fy = np.fft.fftshift(np.fft.fftfreq(n))[:, None]
    fx = np.fft.rfftfreq(n)[None, :]
    r = np.hypot(fy, fx)
    per = np.where(r > 0, um / 1000 / np.maximum(r, 1e-12), 0)
    band = (per >= PERIOD_MM[0]) & (per <= PERIOD_MM[1])
    i = np.argmax(np.where(band, p, 0))
    ring = np.abs(r - r.ravel()[i]) < 2.0 / n
    iy, ix = divmod(i, p.shape[1])
    return float(p.ravel()[i] / np.median(p[ring])), float(per.ravel()[i]), float(np.degrees(np.arctan2(fy[iy, 0], fx[0, ix])))


def mask_peak(m, um):
    n = 1 << int(np.ceil(np.log2(max(m.shape))))
    a = np.zeros((n, n), "f4")
    a[: m.shape[0], : m.shape[1]] = m.astype("f4") - m.mean()
    p = np.abs(np.fft.fftshift(np.fft.rfft2(a), axes=0)) ** 2
    fy = np.fft.fftshift(np.fft.fftfreq(n))[:, None]
    fx = np.fft.rfftfreq(n)[None, :]
    r = np.hypot(fy, fx)
    per = np.where(r > 0, um / 1000 / np.maximum(r, 1e-12), 0)
    band = (per >= 2.0) & (per <= 30.0)
    i = np.argmax(np.where(band, p, 0))
    iy, ix = divmod(i, p.shape[1])
    return float(per.ravel()[i]), float(np.degrees(np.arctan2(fy[iy, 0], fx[0, ix])))


def angle_diff(a, b):
    d = abs((a - b) % 180)
    return min(d, 180 - d)


def mask_power_at(m, period_mm, angle_deg, um):
    """Normalised power of the surface mask at the line frequency and its sub-harmonics (period x1, x2, x3)."""
    n = 1 << int(np.ceil(np.log2(max(m.shape))))
    a = np.zeros((n, n), "f4")
    a[: m.shape[0], : m.shape[1]] = m.astype("f4") - m.mean()
    p = np.abs(np.fft.fftshift(np.fft.rfft2(a), axes=0)) ** 2
    fy = np.fft.fftshift(np.fft.fftfreq(n))[:, None]
    fx = np.fft.rfftfreq(n)[None, :]
    r = np.hypot(fy, fx)
    out = []
    for h in (1, 2, 3):
        f = um / 1000 / (period_mm * h)
        ty, tx = f * np.sin(np.radians(angle_deg)), f * np.cos(np.radians(angle_deg))
        if tx < 0:
            ty, tx = -ty, -tx
        near = (np.abs(fy - ty) <= 1.5 / n) & (np.abs(fx - tx) <= 1.5 / n)
        ring = np.abs(r - f) < 2.0 / n
        out.append(float(p[near].max() / np.median(p[ring])) if near.any() else 0.0)
    return out


def analyse(q, um):
    m = (q[0] != 0) | (q[1] != 0)
    core = ndi.binary_erosion(m, iterations=EDGE)
    if core.sum() * (um / 1000) ** 2 < 25:
        return None
    s = [line_peak(q[k], core, um) for k in (0, 1)]
    k = int(s[1][0] > s[0][0])
    strength, period, angle = s[k]
    seam_power = mask_power_at(m, period, angle, um)
    return {"primary_order": ("neg", "pos")[k], "line_strength": round(strength, 1),
            "other_order_strength": round(s[1 - k][0], 1), "order_specific": round(strength - s[1 - k][0], 1),
            "period_mm": round(period, 2), "angle_deg": round(angle),
            "mask_power_x1_x2_x3": [round(v, 1) for v in seam_power], "seam_artifact": max(seam_power) >= SEAM,
            "core_mm2": round(float(core.sum()) * (um / 1000) ** 2, 1)}


def main():
    folder, out = Path(sys.argv[1]), Path(sys.argv[2])
    um = float(sys.argv[sys.argv.index("--um") + 1]) if "--um" in sys.argv else 9.362
    rows = []
    for f in sorted(folder.glob("*-rect.npy")):
        r = analyse(np.load(f).astype("f4"), um)
        if r:
            rows.append({"surface": f.name[: -len("-rect.npy")], **r})
    rows.sort(key=lambda r: (r["seam_artifact"], -r["order_specific"]))
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows[:15]:
        print(r["surface"][:38], r["order_specific"], r["period_mm"], "SEAM" if r["seam_artifact"] else "")


if __name__ == "__main__":
    main()

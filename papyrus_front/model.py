"""Normal displacement network. Inputs are binary-mask profiles and geometry."""

import numpy as np
import torch
from scipy import ndimage as nd
from torch import nn
from torch.nn import functional as F

# Central depth is at sample 32, positive along the cross product of row and column.
STATES = 33


def blur(q, v, s):
    h = nd.gaussian_filter(np.where(v[..., None], q, 0.0), (s, s, 0), mode="nearest")
    m = nd.gaussian_filter(v.astype("f"), s, mode="nearest")
    return h / np.maximum(0.0001, m[..., None])


def condense(r):
    # Depth samples from -24 to 24 every other voxel.
    return 0.25 * r[..., 7:56:2] + 0.5 * r[..., 8:57:2] + 0.25 * r[..., 9:58:2]


def features(q, n, k, v, r, b):
    """One normal profile, a local calibration and six chart channels per point."""
    if k.dtype != bool or v.dtype != bool or r.shape != v.shape + (65,):
        raise ValueError("Inconsistent profile arrays")
    h, w = k.shape
    pixels = (k & v).sum()
    if pixels < 2:
        raise ValueError("insufficient anchors")
    a = condense(r.astype("f"))
    # Occupancy of the same binary mask at the supplied anchor points.
    base = a[k & v].mean(0)
    profile = (base[8:17] - np.float32(0.2)) * 2.0
    bias = np.clip(b[0], -1.8, 1.8).item() * float(b[2] > 0.25)
    cal = np.broadcast_to(profile, (h, w, 9)).copy()
    scale = np.minimum(64.0, nd.distance_transform_edt(~k)).astype("f") / 64.0
    sag = []
    for s, norm in [(1.65, 0.72), (4.0, 2.0), (9.0, 4.5)]:
        adjust = np.sum((blur(q, v, s) - q) * n, -1)
        sag.append(np.tanh(adjust / norm))
    planes = [
        2.0 * (a - 0.20),
        cal,
        np.stack([k.astype("f"), scale, np.full_like(scale, bias / 1.4), *sag], -1),
    ]
    out = np.concatenate(planes, -1).astype("f")
    return np.ascontiguousarray(np.moveaxis(np.where(v[..., None], out, 0.0), -1, 0))


def invert(x):
    # Change normal convention, leaving chart coordinates unchanged.
    a = x.copy()
    a[:25] = x[24::-1]
    a[25:34] = x[33:24:-1]
    a[36:40] *= -1.0
    return a


def conv(ci, co, stride=1, dilation=1):
    return nn.Sequential(
        nn.Conv2d(ci, co, 3, stride, padding=dilation, dilation=dilation, bias=False),
        nn.BatchNorm2d(co),
        nn.SiLU(),
    )


class Block(nn.Module):
    def __init__(self, width, dilation=1):
        super().__init__()
        self.p = nn.Sequential(
            conv(width, width, dilation=dilation),
            nn.Conv2d(width, width, 3, padding=1, bias=False),
            nn.BatchNorm2d(width),
        )

    def forward(self, x):
        return F.silu(x + self.p(x))


class Depth(nn.Module):
    """A three-resolution encoder and decoder predicting 33 depth logits."""

    def __init__(self, width=24):
        super().__init__()
        c = width
        m = width * 2
        self.stem = nn.Sequential(conv(40, c), Block(c))
        self.halfscale = nn.Sequential(conv(c, m, 2), Block(m))
        self.context = nn.Sequential(conv(m, m, 2), Block(m), Block(m, 2), Block(m))
        self.link = nn.Sequential(conv(m + m, m), Block(m))
        self.out = nn.Sequential(conv(m + c, c), Block(c), nn.Conv2d(c, STATES, 1))

    def forward(self, x):
        a = self.stem(x)
        b = self.halfscale(a)
        c = self.context(b)
        g = F.interpolate(c, size=b.shape[-2:], mode="bilinear", align_corners=False)
        z = self.link(torch.cat((g, b), 1))
        y = F.interpolate(z, size=a.shape[-2:], mode="bilinear", align_corners=False)
        return self.out(torch.cat((y, a), 1))


def value(z):
    grid = torch.arange(-16, 17, device=z.device, dtype=torch.float32)[
        None, :, None, None
    ]
    return (F.softmax(z.float(), 1) * grid).sum(1)

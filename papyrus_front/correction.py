"""Optional CPU inference on a completed geometric forecast."""

from pathlib import Path

import numpy as np
import torch
from safetensors.torch import load_file
from scipy import ndimage as nd

from ._geometry import bounds, normals
from .model import Depth, features, invert

DEFAULT = Path(__file__).with_name("front.safetensors")
GRID = np.arange(-16, 17, dtype=np.float32)[:, None, None]


@torch.inference_mode()
def _votes(net, patch, views):
    # Inverting the normal must invert the output's depth axis as well.
    orders = {2: (0, 4), 4: (0, 4, 2, 6), 8: (0, 4, 2, 6, 1, 5, 3, 7)}
    acc = np.zeros((33,) + patch.shape[1:], np.float32)
    for idx in orders[views]:
        turns = idx % 4
        x = np.rot90(invert(patch) if idx >= 4 else patch, turns, axes=(1, 2))
        t = torch.from_numpy(np.ascontiguousarray(x)[None]).contiguous(
            memory_format=torch.channels_last
        )
        p = net(t)[0].float().softmax(0).numpy()
        acc += np.rot90(p[::-1] if idx >= 4 else p, -turns, axes=(1, 2))
    return acc / np.float32(views)


def _sections(length):
    if length <= 512:
        yield slice(None), slice(None), slice(None)
        return
    # The interior is disjoint. Give the network 64 samples of context on
    # each internal edge and preserve alignment of the strided convolutions.
    for i in range(0, length, 384):
        j = min(i + 384, length)
        a = max(0, i - 64)
        yield slice(a, min(j + 64, length)), slice(i - a, j - a), slice(i, j)


class Corrector:
    """Infer a displacement distribution at each node on the forecast.

    The optional weights file contains only tensors. Set CPU thread count
    with torch.set_num_threads before tracing. Each instance can be reused.
    """

    def __init__(self, weights=DEFAULT, *, views=4):
        if views not in (2, 4, 8):
            raise ValueError("views must be 2, 4 or 8")
        self.views = views
        net = Depth()
        net.load_state_dict(load_file(str(weights), device="cpu"), strict=True)
        self.network = net.eval().to(memory_format=torch.channels_last)
        if any(not torch.isfinite(a).all().item() for a in net.state_dict().values()):
            raise ValueError("Nonfinite weights")

    def predict(self, x):
        shape = x.shape[1:]
        height = np.empty(shape, np.float32)
        support = np.empty_like(height)
        for ay, by, cy in _sections(shape[0]):
            for ax, bx, cx in _sections(shape[1]):
                p = _votes(self.network, x[:, ay, ax], self.views)[:, by, bx]
                h = (p * GRID).sum(0)
                height[cy, cx] = h
                support[cy, cx] = (p * (np.abs(GRID - h) <= 2.0)).sum(0)
        if not np.isfinite(height).all() or not np.isfinite(support).all():
            raise ArithmeticError("Invalid model output")
        return height, np.clip(support, 0.0, 1.0)

    def refine(self, field, xyz, valid, known, cal):
        """Update only new cells. Query the same volume as the geometric step."""
        moving = valid & ~known
        zone = nd.binary_dilation(moving, iterations=14) & valid
        if not np.any(moving) or np.count_nonzero(known & zone) < 2:
            raise ValueError("Correction needs an extension touching known vertices")
        normal = normals(xyz, valid, 1.8)
        r, c = bounds(zone)
        rays = np.zeros(valid.shape + (65,), np.float32)
        rays[zone] = field.profiles(xyz[zone], normal[zone])
        x = features(xyz, normal, known, zone, rays, cal.as_array())[:, r, c]
        delta, prob = self.predict(x)
        shifted = xyz.copy()
        support = np.full(valid.shape, np.nan, dtype=np.float32)
        mask = moving[r, c]
        shifted[r, c][mask] += normal[r, c][mask] * delta[mask, None]
        support[r, c][mask] = prob[mask]
        return shifted, support

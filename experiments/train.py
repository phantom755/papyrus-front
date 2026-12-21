"""Reproduce the deterministic CPU correction run. Model selection is separate."""

import argparse
import json
import random
import time
from copy import deepcopy
from pathlib import Path

import numpy as np
import torch
from safetensors.torch import save_file
from scipy import ndimage as nd
from torch.nn import functional as F

from papyrus_front.model import Depth, features, invert, value

from .examples import TRAIN, VALIDATE, records


def data(path):
    with np.load(path) as t:
        x = features(t["q"], t["n"], t["k"], t["v"], t["r"] * 0.1, t["b"])
        return x, t["y"].astype("f"), t["sup"], t["k"]


def regularize(x, z, rng):
    shape = z[0].shape
    g = int(rng.integers(2, 6))
    phi = nd.zoom(
        rng.normal(size=(g, g)).astype("f"), [shape[0] / g, shape[1] / g], order=3
    )
    assert phi.shape == shape
    offset = np.clip(rng.uniform(0.45, 4.5) * phi, -9.5, 9.5) * np.clip(
        x[35] * 6.0, 0, 1
    )
    keep = (z[1] > 0) & (abs(z[0] - offset) < 18.0)
    z = z.copy()
    z[0] -= offset
    z[1] = keep
    x = x.copy()
    # Shift two-voxel samples within a local depth band, with a replicated boundary.
    u = np.arange(25, dtype="f")[:, None, None] + 0.5 * offset[None]
    idx = np.clip(np.floor(u), 0, 23).astype("i")
    f = np.clip(u - idx, 0.0, 1.0).astype("f")
    a = np.take_along_axis(x, idx, axis=0)
    b = np.take_along_axis(x, idx + 1, axis=0)
    x[:25] = a + f * (b - a)
    for j, (sd, norm) in enumerate(((1.65, 0.72), (4.0, 2.0), (9.0, 4.5))):
        adjustment = nd.gaussian_filter(offset, sd, mode="nearest") - offset
        x[37 + j] = np.tanh(
            np.arctanh(np.clip(x[37 + j], -0.998, 0.998)) + adjustment / norm
        )
    return x, z


def focus(z, y, sup, seed):
    z = z.float()
    grid = torch.arange(-16, 17, device=z.device, dtype=torch.float32)[
        None, :, None, None
    ]
    target = F.softmax(-0.5 * ((grid - y[:, None].clamp(-16.0, 16.0)) / 1.04) ** 2, 1)
    ce = -(F.log_softmax(z, 1) * target).sum(1)
    d = value(z)
    residual = d - y
    distance = F.smooth_l1_loss(d, y, reduction="none", beta=1.3)
    loss = ce + 0.11 * distance + 0.53 * torch.log1p(residual.square() / 4.0)
    w = sup.float() + seed.float() * 0.30
    # Avoid short cliffs in the estimate by supervising differences at two radii.
    total = (loss * w).sum() / w.sum().clamp_min(1.0)
    for step in (2, 8):
        for axis in (1, 2):
            mask = w.transpose(1, axis)
            gate = mask[:, step:] * mask[:, :-step]
            r = residual.transpose(1, axis)
            pair = torch.log1p((r[:, step:] - r[:, :-step]).square() / 3.0)
            total = total + 0.045 * (pair * gate).sum() / gate.sum().clamp_min(1.0)
    return total


def read(paths):
    out = []
    for f in paths:
        x, y, v, k = data(f)
        if not np.isfinite(x).all() or not np.isfinite(y).all():
            raise ValueError("Invalid training data")
        out.append((np.rint(48 * np.clip(x, -2.6, 2.6)).astype("i1"), y, v, k))
    return out


def batch(items, rng, sz, b, dev):
    inp = []
    aux = []
    for _j in range(b):
        u, y, v, k = items[rng.integers(len(items))]
        r, c = rng.integers(0, 193 - sz, size=2)
        tr = rng.integers(4)
        flip = bool(rng.integers(2))
        x = u[:, r : r + sz, c : c + sz].astype("f") / 48.0
        z = np.stack(
            (
                y[r : r + sz, c : c + sz],
                v[r : r + sz, c : c + sz],
                k[r : r + sz, c : c + sz],
            )
        )
        if rng.random() < 0.32:
            x, z = regularize(x, z, rng)
        if rng.integers(2):
            x = invert(x)
            z[0] *= -1
        if flip:
            x = x[:, :, ::-1]
            z = z[:, :, ::-1]
        inp.append(np.rot90(x, tr, axes=(1, 2)))
        aux.append(np.rot90(z, tr, axes=(1, 2)))
    xx = torch.from_numpy(np.stack(inp)).to(dev, memory_format=torch.channels_last)
    yy = torch.from_numpy(np.stack(aux)).to(dev)
    return xx, yy[:, 0], yy[:, 1], yy[:, 2]


@torch.no_grad()
def validate(m, tests, dev):
    m.eval()
    res = []
    for a, y, v, _k in tests:
        x = torch.tensor(a.astype("f") / 48.0, device=dev)[None].contiguous(
            memory_format=torch.channels_last
        )
        z = value(m(x))[0].cpu().numpy()
        d = y[v]
        e = d - z[v]

        def stats(t):
            u = abs(t)
            return [
                np.mean(np.minimum(u, 16.0)),
                100.0 * np.mean(u <= 2.0),
                100.0 * np.mean(u >= 6.0),
                100.0 * np.mean(np.clip((6.25 - u) / 4.25, 0.0, 1.0)),
            ]

        res.append(stats(d) + stats(e))
    m.train()
    return np.array(res)


def run(folder, output, *, through=6000):
    if through < 1 or through > 6000:
        raise ValueError("Choose 1 to 6000 optimizer steps")
    dev = "cpu"
    width, b, sz, steps = 24, 6, 80, 6000
    seed = 482995
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(5)
    rng = np.random.default_rng(seed)
    paths = sorted((num, folder / "correction" / name) for num, _, name in records())
    training = [p for num, p in paths if num in TRAIN]
    testing = [p for num, p in paths if num in VALIDATE]
    if (
        len(training) != 168
        or len(testing) != 12
        or not all(p.is_file() for _, p in paths)
    ):
        raise ValueError("Generate all examples before training")
    output.mkdir(exist_ok=False, parents=True)
    config = {
        "seed": seed,
        "width": width,
        "batch": b,
        "crop": sz,
        "schedule_steps": steps,
        "requested_steps": through,
        "device": dev,
        "torch": str(torch.__version__),
        "numpy": str(np.__version__),
        "train": [p.name for p in training],
        "validate": [p.name for p in testing],
    }
    (output / "training.json").write_text(json.dumps(config, indent=2))
    items = read(training)
    tests = read(testing)
    m = Depth(width).to(dev, memory_format=torch.channels_last)
    ema = deepcopy(m)
    ema.requires_grad_(False)
    optim = torch.optim.AdamW(m.parameters(), lr=0.002, weight_decay=0.012)
    sched = torch.optim.lr_scheduler.OneCycleLR(
        optim,
        max_lr=0.0024,
        total_steps=steps,
        pct_start=0.10,
        div_factor=8.0,
        final_div_factor=8.0,
    )
    stamp = time.monotonic()
    print("model", sum(p.numel() for p in m.parameters()), flush=True)
    log = []
    lc = []
    for i in range(through):
        x, y, v, k = batch(items, rng, sz, b, dev)
        optim.zero_grad(set_to_none=True)
        z = m(x)
        loss = focus(z, y, v, k)
        if not torch.isfinite(loss):
            raise RuntimeError("invalid")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(), 1.5)
        optim.step()
        sched.step()
        with torch.no_grad():
            factor = max(1.0 / (i + 1), 0.026)
            for her, now in zip(ema.parameters(), m.parameters()):
                her.lerp_(now, factor)
            for her, now in zip(ema.buffers(), m.buffers()):
                if her.is_floating_point():
                    her.lerp_(now, factor)
                else:
                    her.copy_(now)
        lc.append(float(loss.detach().item()))
        if (i + 1) % 300 == 0 or i + 1 == through or i == 0:
            stats = validate(ema, tests, dev)
            row = {
                "step": i + 1,
                "loss": float(np.mean(lc)),
                "validation": stats.tolist(),
                "mean": stats.mean(0).tolist(),
                "time_s": time.monotonic() - stamp,
                "lr": float(sched.get_last_lr()[0]),
            }
            log.append(row)
            print(
                "step",
                i + 1,
                round(row["loss"], 3),
                "val before/after MAE hit2 wrong6 score",
                stats.mean(0).round(3),
                "s",
                round(row["time_s"], 2),
                flush=True,
            )
            (output / "curve.json").write_text(json.dumps(log, indent=1))
            if i > 0 or through == 1:
                save_file(
                    {
                        k: t.detach().cpu().contiguous()
                        for k, t in ema.state_dict().items()
                    },
                    output / f"iter-{i + 1}.safetensors",
                )
            lc = []


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument(
        "--through",
        type=int,
        default=6000,
        help="stop early without changing the 6000-step schedule",
    )
    args = ap.parse_args()
    run(args.data, args.output, through=args.through)

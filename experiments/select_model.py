"""Compare 20 EMA checkpoints on the same 12 validation masks. No benchmark data."""

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from papyrus_front._geometry import unit
from papyrus_front.correction import Corrector
from papyrus_front.model import features

from .distance import error
from .examples import VALIDATE, chart, records


def metrics(p, n, mask, q, v):
    offset, lateral = error(p, n, mask, q, v)
    a = np.abs(offset)
    # Approximate half-spacing for this selection experiment only.
    credit = np.where(lateral <= 3.0, np.clip((6.25 - a) / 4.25, 0.0, 1.0), 0.0)
    return np.array(
        [
            100 * credit.mean(),
            100 * np.mean((lateral > 3.0) | (a >= 6.25)),
            100 * np.mean(lateral > 3.0),
        ]
    )


def sample(data, num, idx, filename, corrector):
    full, _ = chart(data, num, idx)
    p = full[32:-32, 32:-32]
    normal = unit(np.cross(*np.gradient(full, axis=(0, 1))))[32:-32, 32:-32]
    with np.load(data / "correction" / filename) as t:
        q, n, k, v = t["q"], t["n"], t["k"], t["v"]
        x = features(q, n, k, v, t["r"].astype("f") * 0.1, t["b"])
    s = v & ~k
    height, _ = corrector.predict(x)
    refined = q + n * (height * s)[..., None]
    return np.stack([metrics(p, normal, s, u, v) for u in (q, refined)])


def assess(data, checkpoint):
    corrector = Corrector(checkpoint, views=4)
    values = {}
    for num, idx, filename in records():
        if num in VALIDATE:
            values[filename] = sample(data, num, idx, filename, corrector).tolist()
    result = np.array(list(values.values()))
    return {
        "metrics": ["score", "wrong_pct", "missing_pct"],
        "order": ["geometric", "model"],
        "means": result.mean(0).tolist(),
        "failures": (result[:, :, 1] > 10).sum(0).tolist(),
        "cases": values,
    }


def select(data, output):
    torch.set_num_threads(4)
    tests = {}
    for step in range(300, 6001, 300):
        results = assess(data, output / f"iter-{step}.safetensors")
        tests[step] = results
        print(step, results["means"][1][0], results["failures"][1], flush=True)
    best = max(tests, key=lambda i: tests[i]["means"][1][0])
    record = {"step": best, "tests": tests}
    (output / "selection.json").write_text(
        json.dumps(record, indent=2, allow_nan=False) + "\n"
    )
    return best


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("data", type=Path)
    cli.add_argument("weights", type=Path)
    args = cli.parse_args()
    print("Selected iteration", select(args.data, args.weights))

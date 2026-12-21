"""Generate both forecasts in one pass. This module never opens a reference file."""

import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import torch

from papyrus_front.correction import DEFAULT, Corrector
from papyrus_front.open_data import public_field
from papyrus_front.trace import solve

WEIGHTS = "e68c4c444a2dfbfaeb67045b023dd8ed13353e2ec292bd6791adb52672d48a63"
GROUPS = {"development": (56, 57), "held": (58, 59)}
SIZES = {"0211": 224, "0841": 304, "1447": 352}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Record:
    """Retain the pre-correction mesh for a paired ablation."""

    def __init__(self, model):
        self.model = model

    def refine(self, field, xyz, valid, known, cal):
        self.start = perf_counter()
        self.load = field.load_seconds
        self.initial = xyz.copy()
        self.valid = valid & np.all((xyz >= 0) & (xyz < field.shape[::-1]), axis=-1)
        self.initial[~self.valid] = -1
        return self.model.refine(field, xyz, valid, known, cal)


def groups(data, split):
    if split == "transfer":
        for code in SIZES:
            yield (
                code,
                [
                    data / "transfer" / code / name
                    for name in ("forward", "backward", "hole")
                ],
            )
        return
    for num in GROUPS[split]:
        for place in ("L0", "L1", "L2"):
            source = data / "tasks"
            paths = source.glob(f"0139_w{num:03d}__*__{place}")
            yield (
                "0139",
                sorted(
                    (p for p in paths if p.is_dir()),
                    key=lambda p: (int(p.name.split("_s")[-1].split("_")[0]), p.name),
                ),
            )


def predict(path, field, model):
    with np.load(path / "input.npz") as data:
        xyz, k, s = data["xyz"], data["known"], data["region"]
    if not np.all(xyz[~k] == -1):
        raise ValueError("An input contains coordinates outside the seed mask")
    stage = Record(model)
    before = field.load_seconds
    count = len(field.tiles)
    start = perf_counter()
    out = solve(field, xyz, k, s, corrector=stage, pitch=5.07, overhang=True)
    end = perf_counter()
    if not np.array_equal(stage.initial[out.known], xyz[k]) or not np.array_equal(
        out.xyz[out.known], xyz[k]
    ):
        raise ArithmeticError("Lost or changed anchors")
    if not np.array_equal(out.requested.sum(), s.sum()):
        raise ArithmeticError("Invalid target extent")
    return {
        "geometric": stage.initial,
        "geometric_valid": stage.valid,
        "front": out.xyz,
        "front_valid": out.valid,
        "known": out.known,
        "requested": out.requested,
        "source_origin": np.array(out.source_origin),
        "support": out.support,
    }, {
        "geometric_s": stage.start - start,
        "geometric_io_s": stage.load - before,
        "total_s": end - start,
        "io_s": field.load_seconds - before,
        "new_tiles": len(field.tiles) - count,
        "tiles": len(field.tiles),
    }


def generate(data, split, open_field, *, check=lambda: None):
    torch.set_num_threads(4)
    if digest(DEFAULT) != WEIGHTS:
        raise ValueError("Unexpected correction weights")
    model = Corrector(views=4)
    n = 0
    for code, paths in groups(data, split):
        check()
        with open_field(code) as field:
            for folder in paths:
                check()
                n += 1
                destination = folder / "forecast.npz"
                if destination.exists():
                    continue
                pred, times = predict(folder, field, model)
                stats = dict(
                    weights=WEIGHTS,
                    input_sha256=digest(folder / "input.npz"),
                    shape=list(pred["known"].shape),
                    **times,
                )
                with destination.with_suffix(".part").open("wb") as f:
                    np.savez(f, **pred)
                (folder / "timing.json").write_text(json.dumps(stats, indent=2) + "\n")
                destination.with_suffix(".part").replace(destination)
                print(
                    code,
                    folder.name,
                    stats["shape"],
                    round(times["total_s"], 3),
                    "s",
                    len(field.tiles),
                    "tiles",
                    flush=True,
                )
    if n != {"development": 33, "held": 47, "transfer": 9}[split]:
        raise ValueError(f"Unexpected number of inputs in {split}: {n}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("split", choices=(*GROUPS, "transfer"))
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()

    def source(code):
        return public_field(
            code, args.data / "cache", offline=args.offline, workers=3, max_tiles=1200
        )

    generate(args.data, args.split, source)


if __name__ == "__main__":
    main()

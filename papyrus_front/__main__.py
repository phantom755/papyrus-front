"""Extend a dense tifxyz seed or fill a missing rectangle using a binary surface prediction."""

import argparse
import json
from pathlib import Path

import numpy as np

from . import tifxyz
from .field import Field
from .open_data import VOLUMES, public_field
from .trace import extend, solve


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path, help="input segment directory")
    cli.add_argument("out", type=Path, help="new tifxyz directory")
    vol = cli.add_mutually_exclusive_group(required=True)
    vol.add_argument(
        "--m7", type=Path, help="local binary Zarr array path, including level"
    )
    vol.add_argument(
        "--public",
        choices=sorted(VOLUMES),
        help="read tiles of this public scroll (see data terms)",
    )
    cli.add_argument("--cache", type=Path, default=Path(".cache"))
    cli.add_argument(
        "--offline", action="store_true", help="disallow public tile downloads"
    )
    cli.add_argument("--workers", type=int, default=3, help="concurrent tile readers")
    cli.add_argument(
        "--max-tiles",
        type=int,
        default=768,
        help="cap on packed 192-cube tiles per trace",
    )
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--grow", type=int, metavar="CELLS", help="extension in output intervals"
    )
    mode.add_argument(
        "--fill",
        type=int,
        nargs=4,
        metavar=("TOP", "LEFT", "BOTTOM", "RIGHT"),
        help="all-missing block in the input, half-open indices",
    )
    cli.add_argument(
        "--side",
        choices=("top", "left", "bottom", "right"),
        help="growth edge (default right)",
    )
    cli.add_argument(
        "--seed-box",
        type=int,
        nargs=4,
        metavar=("TOP", "LEFT", "BOTTOM", "RIGHT"),
        help="crop to a dense seed before growing, half-open indices",
    )
    cli.add_argument(
        "--subdivide",
        type=int,
        default=1,
        help="dense seed subdivision before growth, typically 4 for a native 20-voxel mesh",
    )
    cli.add_argument(
        "--pitch",
        type=float,
        help="override input spacing in voxels, before subdivision",
    )
    cli.add_argument("--tight", action="store_true", help="suppress one-sided overhang")
    cli.add_argument(
        "--geometry-only", action="store_true", help="skip the neural correction"
    )
    cli.add_argument("--threads", type=int, default=4, help="CPU inference threads")
    cli.add_argument(
        "--diagnostics", type=Path, help="optional new .npz path for masks and support"
    )
    return cli


def main(argv=None):
    cli = parser()
    a = cli.parse_args(argv)
    if a.out.exists() or a.out.is_symlink():
        cli.error("Choose a new output directory")
    if a.diagnostics is not None and (
        a.diagnostics.exists()
        or a.diagnostics == a.out
        or a.diagnostics.suffix != ".npz"
    ):
        cli.error("Choose a new .npz diagnostics file outside the output folder")
    if a.fill and (a.side or a.seed_box or a.subdivide != 1):
        cli.error("--side, --seed-box and --subdivide apply only to --grow")
    if a.grow is not None and a.grow < 4:
        cli.error("Grow by at least four intervals")
    if not 1 <= a.threads <= 128:
        cli.error("--threads must be between 1 and 128")
    chart = tifxyz.read(a.source, pitch=a.pitch)
    if a.fill:
        target = np.zeros_like(chart.valid)
        target[tifxyz.rectangle(target.shape, a.fill)] = True
        if np.any(target & chart.valid):
            cli.error("The fill box must contain missing vertices only")
        pitch = chart.pitch
    else:
        seed, pitch = tifxyz.seed_from_chart(chart, a.seed_box, a.subdivide)
    corrector = None
    if not a.geometry_only:
        import torch

        from .correction import Corrector

        torch.set_num_threads(a.threads)
        corrector = Corrector()
    opts = {"max_tiles": a.max_tiles, "workers": a.workers}
    field = (
        public_field(a.public, a.cache, offline=a.offline, **opts)
        if a.public
        else Field.from_zarr(a.m7, **opts)
    )
    args = {"overhang": not a.tight, "corrector": corrector, "pitch": pitch}
    with field:
        if a.fill:
            result = solve(field, chart.xyz, chart.valid, target, **args)
        else:
            result = extend(field, seed, a.grow, side=a.side or "right", **args)
    if not result.added.any():
        raise ValueError("No new valid vertices inside the volume")
    tifxyz.write(a.out, result)
    if a.diagnostics is not None:
        a.diagnostics.parent.mkdir(parents=True, exist_ok=True)
        with a.diagnostics.open("xb") as f:
            np.savez_compressed(
                f,
                valid=result.valid,
                known=result.known,
                requested=result.requested,
                support=result.support,
                source_origin=np.array(result.source_origin),
            )
    print(
        json.dumps(
            {
                "path": str(a.out),
                "shape": list(result.valid.shape),
                "pitch": float(result.pitch),
                "preserved": int(result.known.sum()),
                "added": int(result.added.sum()),
                "absent_requested": int(np.sum(result.requested & ~result.valid)),
                "source_origin": list(result.source_origin),
                "tiles": len(field.tiles),
                "corrected": corrector is not None,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

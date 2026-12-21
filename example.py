"""A cylindrical two-layer phantom or a real public seed from PHerc.0211."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from papyrus_front import tifxyz
from papyrus_front.field import Field
from papyrus_front.open_data import download, public_field, save
from papyrus_front.trace import extend


def phantom():
    z, x = np.ogrid[:316, :316]
    distance = np.hypot(z - 156, x - 156)
    shells = (np.abs(distance - 120) < 1.1) | (np.abs(distance - 106) < 1.1)
    volume = np.broadcast_to(shells[:, None, :], (316, 260, 316))
    r, c = np.mgrid[:35, :12]
    angle = (c - 9) * 5.0 / 120
    seed = np.stack(
        (156 + 120 * np.sin(angle), 36 + 5 * r, 156 + 120 * np.cos(angle)), axis=-1
    )
    return Field(volume), seed.astype("f"), 5.0, 24


def real(cache, offline):
    manifest = json.loads(
        Path(__file__).with_name("experiments").joinpath("inputs.json").read_text()
    )
    folder = cache / "transfer/0211/source.tifxyz"
    for entry in manifest["transfer"]:
        if not entry["file"].startswith("transfer/0211/"):
            continue
        path = cache / entry["file"]
        if path.is_file() or offline:
            raw = path.read_bytes()
        else:
            raw = download(entry["url"], entry["n"])
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("Unexpected public mesh contents")
        if not path.is_file():
            path.parent.mkdir(exist_ok=True, parents=True)
            save(path, raw)
    # Extract the seed before interpolation. No other part of the mesh enters
    # the trace or the cubic interpolation of the seed.
    patch, pitch = tifxyz.seed_from_chart(
        tifxyz.read(folder), box=(28, 109, 61, 119), factor=4
    )
    return (
        public_field("0211", cache, offline=offline, workers=3, max_tiles=160),
        patch,
        pitch,
        88,
    )


def run(root, *, public=False, offline=False, geometry_only=False):
    cache = root / "cache"
    output = root / ("real" if public else "phantom")
    if output.exists():
        raise FileExistsError(
            f"Choose a fresh output location. Already exists: {output}"
        )
    corrector = None
    if not geometry_only:
        import torch

        from papyrus_front.correction import Corrector

        torch.set_num_threads(4)
        corrector = Corrector()
    field, seed, pitch, steps = real(cache, offline) if public else phantom()
    with field:
        result = extend(
            field,
            seed,
            steps,
            side="right",
            overhang=False,
            pitch=pitch,
            corrector=corrector,
        )
    # Both outputs can be opened as separate segments. They share the seed.
    tifxyz.write(
        output / "seed.tifxyz", tifxyz.Chart(seed, np.ones(seed.shape[:2], bool), pitch)
    )
    tifxyz.write(output / "grown.tifxyz", result)
    readback = tifxyz.read(output / "grown.tifxyz")
    np.testing.assert_array_equal(readback.xyz[:, : seed.shape[1]], seed)
    np.testing.assert_array_equal(readback.valid, result.valid)
    np.savez_compressed(
        output / "review.npz",
        known=result.known,
        added=result.added,
        support=result.support,
    )
    report = {
        "source": "PHerc.0211" if public else "synthetic two-layer cylinder",
        "model": not geometry_only,
        "shape": list(readback.valid.shape),
        "unchanged": int(result.known.sum()),
        "new": int(result.added.sum()),
        "blocks": len(field.tiles),
    }
    if not public:
        points = result.xyz[result.added]
        radial = np.hypot(points[:, 0] - 156, points[:, 2] - 156)
        report["max_radial_error_vox"] = round(float(abs(radial - 120).max()), 4)
    text = json.dumps(report, indent=2, allow_nan=False)
    (output / "example.json").write_text(text + "\n")
    print(text)
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "root", type=Path, help="location for the example outputs and optional cache"
    )
    ap.add_argument(
        "--public",
        action="store_true",
        help="download a small PHerc.0211 example under the data terms",
    )
    ap.add_argument("--offline", action="store_true", help="use only the local cache")
    ap.add_argument(
        "--geometry-only", action="store_true", help="skip the optional model"
    )
    args = ap.parse_args()
    run(**vars(args))

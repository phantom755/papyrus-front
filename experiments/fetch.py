"""Fetch or verify pinned small mesh inputs and an isolated benchmark checkout."""

import argparse
import hashlib
import json
from pathlib import Path

from papyrus_front.open_data import BUCKET, download, save

MANIFEST = json.loads(Path(__file__).with_name("inputs.json").read_text())
GROUPS = ("code", "benchmark", "training", "transfer")


def verify(root, group, *, fetch=False):
    root = Path(root).resolve()
    if group not in GROUPS:
        raise ValueError(group)
    total = 0
    for entry in MANIFEST[group]:
        dest = (root / entry["file"]).resolve()
        if not dest.is_relative_to(root):
            raise ValueError("Unexpected path outside requested directory")
        url = entry["url"]
        if group == "code":
            base = (
                "https://raw.githubusercontent.com/nestorvfx/RectoLocalScrollSolvers/"
                + MANIFEST["revision"]
                + "/"
            )
        else:
            base = BUCKET + "PHerc"
        if not url.startswith(base) or not 0 < entry["n"] < 100_000_000:
            raise ValueError("Unexpected source URL or size")
        if dest.exists():
            data = dest.read_bytes()
            # A Git checkout can have native line endings.
            if group == "code" and len(data) != entry["n"]:
                data = data.replace(b"\r\n", b"\n")
        elif fetch:
            data = download(url, entry["n"])
        else:
            raise FileNotFoundError(dest)
        if (
            len(data) != entry["n"]
            or hashlib.sha256(data).hexdigest() != entry["sha256"]
        ):
            raise ValueError(
                f"Wrong or changed file {dest}. Check the pinned revision and hashes."
            )
        if fetch and not dest.exists():
            dest.parent.mkdir(exist_ok=True, parents=True)
            save(dest, data)
        total += len(data)
    print(group, len(MANIFEST[group]), "files verified", total, "bytes", flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("group", choices=GROUPS)
    cli.add_argument(
        "--download", action="store_true", help="download and check missing files"
    )
    args = cli.parse_args()
    verify(args.folder, args.group, fetch=args.download)

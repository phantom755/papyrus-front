"""Compile the field sampler explicitly. No Cargo packages or build downloads."""

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().with_name("native.rs")


def library_path():
    """Load only a library built for this revision and platform."""
    suffix = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:16]
    arch = platform.machine().lower()
    return SOURCE.with_name(f"_sampler_{arch}_{digest}{suffix}")


def build(*, test=False, native=False):
    compiler = shutil.which("rustc")
    if not compiler:
        raise RuntimeError(
            "Install a stable 64-bit Rust toolchain and put rustc on PATH."
        )
    dest = library_path()
    with tempfile.TemporaryDirectory(dir=SOURCE.parent) as scratch:
        args = [compiler, "--edition=2021", str(SOURCE)]
        if test:
            binary = Path(scratch, "unit.exe" if os.name == "nt" else "unit")
            subprocess.run([*args, "--test", "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
        if native:
            args += ["-C", "target-cpu=native"]
        temp = Path(scratch, dest.name)
        subprocess.run(
            [*args, "--crate-type=cdylib", "-C", "opt-level=3", "-o", str(temp)],
            check=True,
        )
        os.replace(temp, dest)
    return dest


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--test", action="store_true", help="also run the Rust unit tests")
    cli.add_argument(
        "--native", action="store_true", help="optimize for this processor"
    )
    options = cli.parse_args()
    print(build(**vars(options)))


if __name__ == "__main__":
    main()

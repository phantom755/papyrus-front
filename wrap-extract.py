"""Select sites only on the source winding and store M7 normal profiles."""
import argparse
import time
import json
import numpy as np

import lab
from papyrus_wrap import mesh, sampling


def sites(code, num, side=32, n=12):
    p, _ = lab.read_mesh(code, num)
    return mesh.choose_sites(p, n, 20261221 + int(code)*100 + num, side=side)


def key(code, num, idx, side=32):
    return f"{code}_w{num:03d}_s{side}_{idx:02d}"


def filename(code, num, idx, side=32):
    return lab.WORK / "profiles" / (key(code, num, idx, side) + ".npz")


def extract(v, num, idx, center, side):
    out = filename(v.code, num, idx, side)
    if out.exists():
        return
    before = time.perf_counter()
    p, scale = lab.read_mesh(v.code, num)
    factor = 4
    q, n = mesh.crop_dense(p, center, side, factor)
    depth = np.arange(-64, 65, dtype="f4")
    v.used.clear()
    v.compressed.clear()
    v.block.cache_clear()
    values = sampling.rays(q, n, depth, v)
    if not np.isfinite(values).all():
        raise ValueError("Patch runs outside the scan")
    record = dict(code=v.code, winding=num, center=center.tolist(), side=side,
                  factor=factor, source=lab.manifest(v.code)[lab.mesh_path(v.code, num)/"x.tif"][0],
                  field=v.prefix, blocks=v.ledger())
    lab.atomic_npz(out, p=q, n=n, center=center, scale=scale*factor,
                   depth=depth, field=np.rint(values).astype("u1"), record=json.dumps(record))
    v.block.cache_clear()
    v.compressed.clear()
    print(out.stem, center.tolist(), "blocks", len(v.used), "downloaded MB", round(v.downloaded/1e6, 2),
          "s", round(time.perf_counter()-before, 2),
          "support", round(float(values.max(2).mean()/255), 3), flush=True)


def run(args):
    lab.low_priority()
    volume = lab.OfficialVolume(args.code, online=args.online, capacity=args.cache)
    jobs = {num: sites(args.code, num, side=args.side, n=args.count) for num in args.w}
    print({num: len(t) for num, t in jobs.items()}, flush=True)
    for idx in range(args.start, args.count):
        for num in args.w:
            if idx >= len(jobs[num]):
                continue
            if (lab.HERE / "STOP").exists():
                return
            lab.check_memory()
            extract(volume, num, idx, jobs[num][idx], args.side)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("code", choices=("0139", "1447"))
    parser.add_argument("w", type=int, nargs="+")
    parser.add_argument("--side", type=int, default=32)
    parser.add_argument("--count", type=int, default=12)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--cache", type=int, default=10)
    parser.add_argument("--online", action="store_true", help="Fetch missing public blocks")
    run(parser.parse_args())

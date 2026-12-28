"""One-pass evaluation of fixed estimators with matched-mask controls."""
import argparse
from dataclasses import asdict
import json
import time
import numpy as np
import lab, reference, extract, evaluate
from papyrus_wrap.solver import Prediction, Settings
from papyrus_wrap.refinement import refine, screen


def compare(profile, target):
    # Reconstruction, refinement and abstention all precede reference access.
    dest = evaluate.estimate(profile, target, "initial")
    with np.load(profile) as source:
        p, n, scale = source["p"], source["n"], source["scale"]
        meta = json.loads(str(source["record"]))
        field = source["field"]
    with np.load(dest) as original:
        sign = int(original["sign"])
        steps = int(original["steps"])
        base = Prediction(original["wrap"],original["score"],original["paths"],
                          original["ordered"],original["support"],float(original["spacing"]))
        methods = {str(k):original[k] for k in original["names"]}
        elapsed = float(original["seconds"])
    start = time.perf_counter()
    refined = refine(field,sign,steps,base)
    xyz, accepted, unstable = screen(p,n,refined,scale,sign=sign)
    elapsed_refine = time.perf_counter()-start
    methods["stable"] = refined.distance
    top = base.confidence >= np.quantile(base.confidence,.20)
    quality = refined.confidence >= np.quantile(refined.confidence,.20)
    saved = lab.WORK/"screened"/dest.name
    lab.atomic_npz(saved, mask=accepted, q=xyz, unstable=unstable, score=refined.confidence,
                   d=refined.distance, source=profile.stem, sign=sign, steps=steps)
    code, num = meta["code"], meta["winding"]
    width = lab.read_mesh(code,num)[0].shape[1]
    u = meta["center"][1] + np.arange(p.shape[1])/meta["factor"] - meta["side"]/2.
    center = np.broadcast_to((u>=.2*(width-1)) & (u<=.8*(width-1)),p.shape[:2])
    with np.load(reference.make(profile,target)) as truth:
        hits = truth["count"]
        y = truth["distance"] * sign
        valid = hits==1
    step = float(np.median(abs(y[valid])))/steps if valid.any() else None
    case = dict(case=dest.stem, row=int(meta["center"][0]), col=int(meta["center"][1]),
                rays=int(hits.size), hits=int(valid.sum()), none=int((hits==0).sum()),
                multiple=int((hits>1).sum()), reversed=int((valid & (y<0)).sum()),
                close=int((valid & (abs(y)<5)).sum()), central=int((valid&center).sum()),
                median_step=round(step,5) if step is not None else None,
                model_step=round(base.spacing,5), accepted=int(accepted.sum()),
                accepted_hits=int((accepted&valid).sum()), unstable=int(unstable.sum()),
                seconds=elapsed, refine_seconds=round(elapsed_refine,5))
    stats=[]
    for zone, mask in (("all",valid),("center",valid & center),("high80",valid & top),
                       ("stable80", valid & quality),("screen",valid & accepted),
                       ("center_screen",valid & center & accepted)):
        if mask.any():
            for method, estimate in methods.items():
                stats.append(dict(case=dest.stem,zone=zone,method=method,
                                  **evaluate.summary(y[mask],estimate[mask], .5*step)))
    return dict(coverage=case, scores=stats)


def run(split, count=8, reverse=False):
    code, windings=evaluate.SPLITS[split]
    folder=lab.HERE/"results"/"fixed"/split
    (folder/"cases").mkdir(exist_ok=True,parents=True)
    cfg=dict(code=code,count=count,windings=windings,base=asdict(Settings()),
             files={k:v for k,v in evaluate.source_digest().items()
                    if k in ("solver.py","refinement.py","baseline.py","mesh.py","sampling.py")})
    cfg_path = folder/"settings.json"
    cfg_text = json.dumps(cfg,indent=2,sort_keys=True)
    if cfg_path.exists() and cfg_path.read_text()!=cfg_text:
        raise ValueError("Use fresh working files after changing an estimator or split")
    cfg_path.write_text(cfg_text)
    cases,rows,pending=[],[],[]
    def checkpoint():
        evaluate.save_table(folder/"coverage.csv",cases)
        evaluate.save_table(folder/"scores.csv",rows)
        evaluate.save_table(folder/"summary.csv",list(evaluate.combine(rows)))
    for i in (reversed(range(count)) if reverse else range(count)):
        for num, target in reference.directed_pairs(code,windings):
            source=extract.filename(code,num,i)
            item=folder/"cases"/(source.stem+f"_to{target:03d}.json")
            if item.exists():
                data=json.loads(item.read_text())
            elif source.exists():
                lab.check_memory(1.45)
                if (lab.HERE/"STOP").exists():
                    raise SystemExit("Stopping by request")
                data=compare(source,target)
                tmp=item.with_suffix(".part")
                tmp.write_text(json.dumps(data))
                tmp.replace(item)
                c=data["coverage"]
                print(item.stem,c["hits"],"single",c["accepted_hits"],"screened",
                      [round(x["bad7"]/x["n"],3) for x in data["scores"]
                       if x["zone"]=="all" and x["method"] in ("first","wrap","stable")],flush=True)
            else:
                pending.append(item.stem)
                continue
            cases.append(data["coverage"])
            rows.extend(data["scores"])
        checkpoint()
    (folder/"pending.json").write_text(json.dumps(pending,indent=2))
    print(split,len(cases),"scored",len(pending),"pending",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("split",nargs="+",choices=list(evaluate.SPLITS))
    parser.add_argument("--reverse",action="store_true")
    args=parser.parse_args()
    lab.low_priority()
    for split in args.split:
        run(split,reverse=args.reverse)

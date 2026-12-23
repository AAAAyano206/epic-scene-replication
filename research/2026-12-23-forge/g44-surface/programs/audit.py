"""Frozen visual and temporal checks for the G44 material variants."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(3)
Q=Path(__file__).resolve().parents[1];D=Q.parent
BASE=D/"g38-inverse/outputs/inverse-120.mp4"
PARTS=D/"g31-light/evidence/parts-24hz.npz"
ASSET=D/"g37-asset/evidence/asset-buffer.npz"
OBS=D/"g26-material/evidence/observations.json"


def quantile(values: list[np.ndarray]) -> np.ndarray:
    return np.percentile(np.concatenate(values),np.linspace(3,97,65))


def run(candidate: Path) -> dict:
    part=np.load(PARTS);asset=np.load(ASSET);obs=json.loads(OBS.read_text())
    base=cv.VideoCapture(str(BASE));test=cv.VideoCapture(str(candidate))
    assert int(base.get(cv.CAP_PROP_FRAME_COUNT))==int(test.get(cv.CAP_PROP_FRAME_COUNT))==480
    samples={g:[[],[]] for g in range(1,6)}; inside=[];outside=[];edge=[];temporal=[[],[]]
    prior=[None,None,None]
    for frame in range(480):
        ok,a=base.read();ok2,b=test.read();assert ok and ok2
        i=frame//5;material=part["material"][i].copy();measured=asset["mask"][i]>0;material[measured]=5
        active=material>0;delta=cv.absdiff(a,b)
        outside.append(float(delta[~active].mean()));inside.append(float(delta[active].mean()) if active.any() else 0.)
        boundary=cv.morphologyEx(active.astype("u1"),cv.MORPH_GRADIENT,np.ones((3,3),"u1"))>0
        edge.append(float(delta[boundary].mean()) if boundary.any() else 0.)
        if frame%5==0:
            ga=cv.cvtColor(a,cv.COLOR_BGR2GRAY);gb=cv.cvtColor(b,cv.COLOR_BGR2GRAY)
            for group in range(1,6):
                mask=material==group
                if mask.sum()>=30:samples[group][0].append(ga[mask]);samples[group][1].append(gb[mask])
            if prior[0] is not None:
                common=active&prior[2]
                if common.sum()>30:
                    temporal[0].append(float(np.abs(ga[common].astype("f4")-prior[0][common]).mean()))
                    temporal[1].append(float(np.abs(gb[common].astype("f4")-prior[1][common]).mean()))
            prior=[ga,gb,active.copy()]
    base.release();test.release();part.close();asset.close()
    errors={}
    for group in range(1,6):
        target_group=min(group,4)
        target=np.median([r["luma"] for r in obs["real"] if r["group"]==target_group and r["hold"]],axis=0)
        target=target-target[32]
        source=quantile(samples[group][0]);candidate_curve=quantile(samples[group][1])
        errors[str(group)]={"source":float(np.abs(source-source[32]-target).mean()),
                            "candidate":float(np.abs(candidate_curve-candidate_curve[32]-target).mean())}
    source_error=float(np.mean([v["source"] for v in errors.values()]))
    candidate_error=float(np.mean([v["candidate"] for v in errors.values()]))
    report={"file":candidate.name,"errors":errors,"source_error":source_error,
            "candidate_error":candidate_error,"delta":candidate_error-source_error,
            "inside_rgb_mae":float(np.mean(inside)),"outside_rgb_mae":float(np.mean(outside)),
            "boundary_rgb_mae":float(np.mean(edge)),
            "temporal_source_p95":float(np.percentile(temporal[0],95)),
            "temporal_candidate_p95":float(np.percentile(temporal[1],95))}
    # Decoded H.264 changes unrelated macroblocks even when pre-encode bytes are
    # exact, so outside_rgb_mae is diagnostic.  The generator asserts outside
    # bytes are zero.  Keep the real underbody class from paying for an average
    # gain elsewhere.
    steel=report["errors"]["5"]
    report["accepted"]=bool(report["delta"]<0 and report["inside_rgb_mae"]>.8 and
        steel["candidate"]<=steel["source"]+.8 and
        report["temporal_candidate_p95"]<=report["temporal_source_p95"]*1.12+.2)
    return report


def main()->None:
    parser=argparse.ArgumentParser();parser.add_argument("candidates",nargs="+",type=Path);args=parser.parse_args()
    rows=[run(p) for p in args.candidates]
    (Q/"evidence/audit.json").write_text(json.dumps(rows,indent=1)+"\n")
    print(json.dumps(rows,indent=1))


if __name__=="__main__":main()

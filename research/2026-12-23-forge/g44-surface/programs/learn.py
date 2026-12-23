"""Learn bounded per-material luminance responses from real-image statistics.

The model operates in linear luminance and never copies reference pixels.  A
train/holdout split is frozen in G26.  Training estimates a monotone residual
quantile map for black paint, glass, tyre rubber and white paint.  A fifth
steel response reuses only the bright-reference spread and applies a physical
view-angle lobe to the measured G37 underbody.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess as sp
import time
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(3)
Q = Path(__file__).resolve().parents[1]
D = Q.parent
OBS = D / "g26-material/evidence/observations.json"
BASE = D / "g38-inverse/outputs/inverse-120.mp4"
PARTS = D / "g31-light/evidence/parts-24hz.npz"
ASSET = D / "g37-asset/evidence/asset-buffer.npz"
ENVIRONMENT = D / "g41-bridge/outputs/street-120.mp4"
P = np.linspace(3, 97, 65)


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def curves() -> tuple[dict[int, dict[str, list[float]]], dict]:
    record = json.loads(OBS.read_text())
    model, audit = {}, {}
    for group in range(1, 5):
        source = [np.asarray(row["luma"], "f4") for key, row in record["source"].items()
                  if int(key.split("-")[0]) == group]
        train = [np.asarray(row["luma"], "f4") for row in record["real"]
                 if row["group"] == group and not row["hold"]]
        hold = [np.asarray(row["luma"], "f4") for row in record["real"]
                if row["group"] == group and row["hold"]]
        assert source and train and hold
        src = np.median(source, axis=0); target = np.median(train, axis=0)
        # Exposure belongs to the current shot.  Learn shape around the median.
        src_c = src - src[32]; target_c = target - target[32]
        predicted = src_c + (target_c - src_c)
        hold_errors = [float(np.abs(predicted - (row - row[32])).mean()) for row in hold]
        source_errors = [float(np.abs(src_c - (row - row[32])).mean()) for row in hold]
        cross_validation=[]
        for index,row in enumerate(train):
            subset=train[:index]+train[index+1:]
            estimate=np.median(subset,axis=0);estimate-=estimate[32]
            truth=row-row[32]
            cross_validation.append([float(np.abs(src_c-truth).mean()),
                                     float(np.abs(estimate-truth).mean())])
        selected = float(np.mean(cross_validation,axis=0)[1]) < float(np.mean(cross_validation,axis=0)[0])
        # Selection uses leave-one-sample-out cross-validation inside training.
        # The frozen validation rows below are reported only after selection.
        model[group] = {"source": src_c.tolist(),
                        "target": (target_c if selected else src_c).tolist()}
        audit[str(group)] = {
            "train_rows": len(train), "holdout_rows": len(hold),
            "source_error": float(np.mean(source_errors)),
            "trained_error": float(np.mean(hold_errors)),
            "cross_validation_source": float(np.mean(cross_validation,axis=0)[0]),
            "cross_validation_model": float(np.mean(cross_validation,axis=0)[1]),
            "selected": selected,
        }
    return model, audit


def apply(frame: np.ndarray, environment: np.ndarray, material: np.ndarray, angle: np.ndarray,
          model: dict[int, dict[str, list[float]]], strength: float) -> tuple[np.ndarray, dict]:
    lab = cv.cvtColor(frame, cv.COLOR_BGR2LAB)
    luminance = lab[..., 0].astype("f4")
    result = luminance.copy()
    changed = np.zeros(material.shape, bool)
    for group in range(1, 6):
        mask = material == group
        if mask.sum() < 30:
            continue
        # Avoid changing the silhouette.  Model-generated boundary locations are
        # motion authority, while the interior is appearance authority.
        interior = cv.erode(mask.astype("u1"), np.ones((3, 3), "u1")) > 0
        if interior.sum() < 20:
            continue
        base_group = min(group, 4)
        src = np.asarray(model[base_group]["source"], "f4")
        target = np.asarray(model[base_group]["target"], "f4")
        values = luminance[interior]
        median = float(np.median(values))
        centered = values - median
        mapped = np.interp(centered, src, target, left=target[0], right=target[-1]) + median
        if group == 2:  # Glass. Increase grazing reflection, keep transmitted detail.
            grazing = (1 - angle[interior] / 255.0) ** 4
            mapped += 4.0 * grazing
        elif group == 3:  # Tyre. Suppress hard synthetic highlights.
            mapped = np.minimum(mapped, median + 34)
        elif group == 5:  # Measured steel. Bounded Schlick-like view response.
            ndv = np.clip(angle[interior] / 255.0, .04, 1.)
            mapped += 8.0 * (1 - ndv) ** 5
        alpha = strength
        result[interior] = values * (1 - alpha) + mapped * alpha
        changed |= interior
    output_lab = lab.copy(); output_lab[..., 0] = np.clip(result, 0, 255).astype("u1")
    # Broad colour in the calibrated real-street render is an incident-light
    # observation.  Transfer only low-frequency chroma to reflective interiors.
    # The environment image itself is never composited into the candidate.
    small=cv.resize(environment,(168,78),interpolation=cv.INTER_AREA)
    broad=cv.resize(cv.GaussianBlur(small,(0,0),3.2),(1344,624),interpolation=cv.INTER_LINEAR)
    incident=cv.cvtColor(broad,cv.COLOR_BGR2LAB)
    reflective=np.isin(material,[1,2,4,5])&changed
    response=(.035+.065*(1-angle.astype("f4")/255.0))[reflective,None]*strength
    output_lab[reflective,1:]=np.clip(output_lab[reflective,1:].astype("f4")*(1-response)+
        incident[reflective,1:].astype("f4")*response,0,255).astype("u1")
    output = cv.cvtColor(output_lab, cv.COLOR_LAB2BGR)
    output[~changed] = frame[~changed]
    delta = cv.absdiff(frame, output)
    return output, {
        "pixels": int(changed.sum()),
        "inside_mae": float(delta[changed].mean()) if changed.any() else 0.,
        "outside_max": int(delta[~changed].max(initial=0)),
    }


def render(name: str, strength: float, model: dict[int, dict[str, list[float]]]) -> dict:
    cap = cv.VideoCapture(str(BASE));env=cv.VideoCapture(str(ENVIRONMENT))
    assert int(cap.get(cv.CAP_PROP_FRAME_COUNT)) == 480
    part = np.load(PARTS); asset = np.load(ASSET)
    output = Q / "outputs" / f"{name}-120.mp4"
    process = sp.Popen([
        "ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", "1344x624", "-r", "120", "-i", "-", "-threads", "3", "-c:v", "libx264",
        "-crf", "10", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(output)], stdin=sp.PIPE)
    rows=[]; started=time.time()
    for index in range(480):
        ok, frame = cap.read();ok2,environment=env.read(); assert ok and ok2
        i=index//5
        material=part["material"][i].copy(); angle=part["view_angle"][i].copy()
        measured=asset["mask"][i]>0
        material[measured]=5; angle[measured]=asset["view_angle"][i][measured]
        image, row=apply(frame, environment, material, angle, model, strength)
        row["frame"]=index; rows.append(row)
        assert process.stdin is not None; process.stdin.write(image.tobytes())
    cap.release();env.release();part.close(); asset.close()
    assert process.stdin is not None; process.stdin.close(); assert process.wait()==0
    return {"name":name,"strength":strength,"seconds":time.time()-started,
            "sha256":sha(output),"frames":rows}


def main() -> None:
    parser=argparse.ArgumentParser();parser.add_argument("--only",choices=["weak","strong"])
    args=parser.parse_args()
    (Q/"outputs").mkdir(parents=True,exist_ok=True);(Q/"evidence").mkdir(exist_ok=True)
    model,audit=curves(); runs=[]
    choices=[(args.only,.38 if args.only=="weak" else .70)] if args.only else [("weak",.38),("strong",.70)]
    for name,strength in choices:runs.append(render(name,strength,model))
    report={"inputs":{"base":sha(BASE),"parts":sha(PARTS),"asset":sha(ASSET),"observations":sha(OBS),
                      "environment":sha(ENVIRONMENT)},
            "holdout":audit,"model":model,"runs":runs}
    (Q/"evidence/training.json").write_text(json.dumps(report,indent=1)+"\n")


if __name__=="__main__":main()

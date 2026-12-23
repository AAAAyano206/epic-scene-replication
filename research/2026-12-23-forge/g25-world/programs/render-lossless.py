#!/usr/bin/env python3
"""Render native 30 Hz depth from one complete Rebar forward replay.

Only the police/vault/tow/cable/contact state is replaced.  Camera code,
vehicle mesh, deformation, tyres, light response and photographic plate
sequence remain those of Rebar F, which makes the three replays comparable.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess as sp
from pathlib import Path
import sys

import numpy as np
import cv2 as cv


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
REBAR = ROOT / "research/2026-12-23-rebar/programs"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scale", choices=("090", "100", "110"), required=True)
    args = parser.parse_args()
    state_path = ROOT / f"research/2026-12-23-forge/substeps/evidence/forward-roof-{args.scale}.csv"
    contact_path = ROOT / f"research/2026-12-23-forge/substeps/evidence/contacts-roof-{args.scale}.csv"
    state = np.genfromtxt(state_path, delimiter=",", names=True).view(np.recarray)
    contact = np.genfromtxt(contact_path, delimiter=",", names=True).reshape(480, 4).view(np.recarray)
    assert len(state) == 480 and np.array_equal(state.tick, np.arange(480))

    sys.path.insert(0, str(REBAR))
    import props
    import render
    # Camera modules imported by render retain the published parent state.
    # Geometry and moving objects consume this replay's complete state.
    props.a = state
    props.p = contact
    render.a = state
    render.props.a = state
    render.props.p = contact

    cv.setNumThreads(1)
    stage = HERE / "inputs"
    stage.mkdir(parents=True, exist_ok=True)
    output = stage / f"lossless-{args.scale}.mp4"
    writer = sp.Popen([
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv444p",
        "-s", "832x480", "-r", "30", "-i", "-", "-an", "-c:v", "libx264",
        "-threads","2", "-preset", "veryfast", "-qp", "0", "-g", "1", "-pix_fmt", "yuv444p", "-movflags", "+faststart", str(output),
    ], stdin=sp.PIPE)
    reference= np.load(HERE.parent / "world4/controls" / f"geometry-{args.scale}.npz")
    ids_ref = reference['ids']
    mismatch=[]
    hashes=[]
    raw_hash=hashlib.sha256()
    uv = bytes([128])*(832*480*2)
    scene = render.Scene("support", np.load(ROOT / "research/2026-12-23-rebar/evidence/light.npy"))
    rows = np.arange(624, dtype=np.float32)[:, None]
    background = np.repeat(130 - 124 * np.clip((rows - 624 * .38) / (624 * .62), 0, 1) ** 1.35, 1344, 1)
    for tick in range(480):
        if tick % 4:
            scene.car(tick)
            continue
        _, geom = scene.frame(tick)
        mismatch.append(int(np.count_nonzero(ids_ref[tick//4]!=geom[:,:,0])))
        visible = geom[:, :, 3] > 0
        z = background.copy()
        z[visible] = geom[:, :, 2].astype(np.float32)[visible] * 65 / 255
        plane = np.rint(255 * np.clip((1 / np.maximum(z, .1) - 1 / 130) / (1 / 4 - 1 / 130), 0, 1) ** .64).astype(np.uint8)
        small=cv.resize(plane,(832,386),interpolation=cv.INTER_AREA)
        y=np.full((480,832),16,np.uint8)
        y[47:433]=np.rint(16 + small.astype(np.float32)*(219./255.)).astype(np.uint8)
        data=y.tobytes()+uv
        hashes.append(hashlib.sha256(data).hexdigest())
        raw_hash.update(data)
        writer.stdin.write(data)
        if tick%80==0:print(args.scale,tick,flush=True)
    for _ in range(9):
        writer.stdin.write(data);raw_hash.update(data)
    writer.stdin.close()
    assert writer.wait()==0 and len(hashes)==120
    decoder=sp.Popen(["ffmpeg","-v","error","-threads","2","-i",str(output),"-pix_fmt","yuv444p","-f","rawvideo","-"],stdout=sp.PIPE)
    decoded=hashlib.file_digest(decoder.stdout,"sha256").hexdigest()
    assert decoder.wait()==0 and decoded==raw_hash.hexdigest()
    assert not any(mismatch),max(mismatch)
    summary=dict(condition=sha(output),raw=raw_hash.hexdigest(),decoded=decoded,encoding="8-bit luma, limited range, all-I qp0, direct area resize with no intermediate video",frames=hashes,geometry_pixels_different=mismatch)
    (stage/f"lossless-{args.scale}.json").write_text(json.dumps(summary,indent=2)+"\n")
    print("done",sha(output))

if __name__=="__main__":main()

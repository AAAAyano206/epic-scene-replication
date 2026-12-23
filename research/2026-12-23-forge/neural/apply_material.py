#!/usr/bin/env python3
"""Apply the learned material field to every independently rendered 120 Hz frame."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np
import torch

from train_material import MaterialField


def writer(path: Path, rate: int, size: tuple[int,int]) -> subprocess.Popen:
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{size[0]}x{size[1]}", "-r", str(rate), "-i", "-",
           "-c:v", "libx264", "-preset", "fast", "-crf", "15", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(path)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def main(args: argparse.Namespace) -> None:
    checkpoint = torch.load(args.model, map_location="cpu", weights_only=True)
    model = MaterialField(float(checkpoint["bound"]))
    model.load_state_dict(checkpoint["state"]); model.to(args.device).eval()
    cap = cv.VideoCapture(str(args.source))
    fps, count = cap.get(cv.CAP_PROP_FPS), int(cap.get(cv.CAP_PROP_FRAME_COUNT))
    width, height = int(cap.get(cv.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))
    if (fps, count, width, height) != (120.0, 480, 1344, 624):
        raise ValueError((fps,count,width,height))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    out = writer(args.output, 120, (width,height))
    residuals=[]
    with torch.inference_mode():
        for i in range(count):
            ok, bgr=cap.read()
            if not ok: raise RuntimeError(i)
            x=torch.from_numpy(bgr[:,:,::-1].copy()).permute(2,0,1)[None].float().to(args.device)/255
            # Tiles bound peak memory and overlap avoids visible seams.
            pred=torch.zeros_like(x); norm=torch.zeros_like(x[:,:1])
            tile,overlap=384,48
            for y in range(0,height,tile-overlap):
                for xx in range(0,width,tile-overlap):
                    y1=min(height,y+tile);x1=min(width,xx+tile)
                    y0=max(0,y1-tile);x0=max(0,x1-tile)
                    z=model(x[:,:,y0:y1,x0:x1])
                    win=torch.ones_like(z[:,:1])
                    if y0>0:win[:,:,:overlap]*=torch.linspace(0,1,overlap,device=x.device)[None,None,:,None]
                    if y1<height:win[:,:,-overlap:]*=torch.linspace(1,0,overlap,device=x.device)[None,None,:,None]
                    if x0>0:win[:,:,:,:overlap]*=torch.linspace(0,1,overlap,device=x.device)[None,None,None,:]
                    if x1<width:win[:,:,:,-overlap:]*=torch.linspace(1,0,overlap,device=x.device)[None,None,None,:]
                    pred[:,:,y0:y1,x0:x1]+=z*win;norm[:,:,y0:y1,x0:x1]+=win
            pred/=norm.clamp_min(1e-4)
            residuals.append(float((pred-x).abs().mean()))
            rgb=(pred[0].permute(1,2,0).clamp(0,1)*255).byte().cpu().numpy()
            out.stdin.write(rgb.tobytes())
            if i%120==0: print(i, residuals[-1], flush=True)
    cap.release(); out.stdin.close()
    if out.wait()!=0: raise RuntimeError("ffmpeg failed")
    stats={"frames":count,"source_fps":fps,"output_fps":120,"mean_abs_residual":float(np.mean(residuals)),
           "max_frame_abs_residual":float(np.max(residuals)),"independent_input_frames":480}
    args.stats.write_text(json.dumps(stats,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--model",type=Path,required=True);p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--stats",type=Path,required=True)
    p.add_argument("--device",default="cuda:0")
    main(p.parse_args())

"""Select the frozen G44 variant and export synchronized review media."""
from __future__ import annotations

import json
import shutil
import subprocess as sp
from pathlib import Path

import cv2 as cv

Q=Path(__file__).resolve().parents[1];D=Q.parent;O=Q/"outputs"
BASE120=D/"g38-inverse/outputs/inverse-120.mp4"
BASE=D/"g38-inverse/outputs/inverse.mp4"


def call(*args:str)->None:
    sp.run(args,check=True)


def export(source:Path,name:str)->None:
    call("ffmpeg","-v","error","-nostdin","-y","-i",str(source),"-vf",
         "select=not(mod(n\\,5)),setpts=N/(24*TB)","-r","24","-threads","3","-c:v","libx264",
         "-crf","14","-preset","veryfast","-pix_fmt","yuv420p","-movflags","+faststart",str(O/f"{name}.mp4"))
    call("ffmpeg","-v","error","-nostdin","-y","-i",str(source),"-vf","setpts=N/(30*TB)",
         "-r","30","-threads","3","-c:v","libx264","-crf","14","-preset","veryfast",
         "-pix_fmt","yuv420p","-movflags","+faststart",str(O/f"{name}-slow.mp4"))


def main()->None:
    audit=json.loads((Q/"evidence/audit.json").read_text())
    accepted=[row for row in audit if row["accepted"]]
    chosen=min(accepted or audit,key=lambda row:row["candidate_error"])
    stem=Path(chosen["file"]).stem.replace("-120","")
    source=O/f"{stem}-120.mp4"
    shutil.copyfile(source,O/"surface-120.mp4")
    export(source,"surface")
    for name in ("weak","strong"):
        export(O/f"{name}-120.mp4",name)
    call("ffmpeg","-v","error","-nostdin","-y","-i",str(BASE),"-i",str(O/"surface.mp4"),
         "-filter_complex","[0:v][1:v]hstack=inputs=2[v]","-map","[v]","-r","24","-threads","3",
         "-c:v","libx264","-crf","14","-preset","veryfast","-pix_fmt","yuv420p","-movflags","+faststart",str(O/"compare.mp4"))
    call("ffmpeg","-v","error","-nostdin","-y","-i",str(BASE120),"-i",str(O/"surface-120.mp4"),
         "-filter_complex","[0:v]setpts=N/(30*TB)[a];[1:v]setpts=N/(30*TB)[b];[a][b]hstack=inputs=2[v]",
         "-map","[v]","-r","30","-threads","3","-c:v","libx264","-crf","14","-preset","veryfast",
         "-pix_fmt","yuv420p","-movflags","+faststart",str(O/"compare-slow.mp4"))
    frames=(0,155,170,185,250,405);left=cv.VideoCapture(str(BASE));right=cv.VideoCapture(str(O/"surface.mp4"));rows=[]
    for index in frames:
        left.set(cv.CAP_PROP_POS_FRAMES,index//5);right.set(cv.CAP_PROP_POS_FRAMES,index//5)
        ok,a=left.read();ok2,b=right.read();assert ok and ok2
        difference=cv.convertScaleAbs(cv.absdiff(a,b),alpha=6.0)
        rows.append(cv.hconcat([a,b,difference]))
    left.release();right.release();cv.imwrite(str(O/"review.jpg"),cv.vconcat(rows),[cv.IMWRITE_JPEG_QUALITY,95])
    (Q/"evidence/selection.json").write_text(json.dumps({"chosen":stem,"accepted_variants":len(accepted),"audit":chosen},indent=1)+"\n")


if __name__=="__main__":main()

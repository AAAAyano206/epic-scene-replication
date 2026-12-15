"""One row per 6 s take. Aligned at 0 s, 2 s, 4 s and frame 143."""

import argparse
import subprocess
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("dest", type=Path)
p.add_argument("movies", nargs="+", type=Path)
a = p.parse_args()
if len(a.movies) < 2 or a.dest.suffix != ".jpg":
    p.error("Supply a .jpg and two or more clips")
inputs = []
filters = []
for i, video in enumerate(a.movies):
    inputs.extend(["-i", str(video)])
    filters.append(
        f"[{i}:v]select='eq(n,0)+eq(n,48)+eq(n,96)+eq(n,143)',scale=420:240,tile=4x1:padding=4:color=0x151515,pad=iw:ih+4:0:0:color=0x151515[v{i}]"
    )
filters.append(
    "".join(f"[v{i}]" for i in range(len(a.movies))) + f"vstack=inputs={len(a.movies)}"
)
subprocess.run(
    [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-y",
        *inputs,
        "-filter_complex",
        ";".join(filters),
        "-frames:v",
        "1",
        "-update",
        "1",
        "-q:v",
        "2",
        str(a.dest),
    ],
    check=True,
)

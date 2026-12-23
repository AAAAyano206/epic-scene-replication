"""Select the measured candidate and build synchronized review media."""
from pathlib import Path
import json
import shutil
import subprocess as sp

HERE = Path(__file__).resolve().parents[1]
FORGE = HERE.parent
OUT = HERE / "outputs"
selected = json.loads((HERE / "evidence/audit.json").read_text())["selected"]
for suffix in ("", "-120", "-slow"):
    shutil.copyfile(OUT / f"{selected}{suffix}.mp4", OUT / f"light{suffix}.mp4")
for suffix, fps in (("", 24), ("-slow", 30)):
    sp.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(OUT / f"neutral{suffix}.mp4"),
            "-i", str(OUT / f"light{suffix}.mp4"), "-filter_complex",
            "[0:v][1:v]hstack=inputs=2[v]", "-map", "[v]", "-r", str(fps), "-threads", "3",
            "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(OUT / f"compare{suffix}.mp4")], check=True)

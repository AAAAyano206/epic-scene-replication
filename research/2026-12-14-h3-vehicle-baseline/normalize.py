"""Conform a native 158-frame FL2VA take to 144 frames with both endpoints retained."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
name = f"c-{int(sys.argv[1])}"
source = root / "outputs" / f"{name}.mp4"
dest = root / "outputs" / f"{name}-6s.mp4"
meta = json.loads((root / "logs" / f"{name}.json").read_text())
if hashlib.sha256(source.read_bytes()).hexdigest() != meta["sha256"]:
    sys.exit("Remote output hash mismatch")
probe = json.loads(
    subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=nb_frames,avg_frame_rate",
            "-of",
            "json",
            str(source),
        ]
    )
)["streams"][0]
if probe != {"avg_frame_rate": "24/1", "nb_frames": "158"}:
    sys.exit(f"Unexpected frame grid: {probe}")
# Same temporal mapping as the endpoint workflow on the H3 deployment. No intermediate images synthesized.
cmd = [
    "ffmpeg",
    "-nostdin",
    "-v",
    "error",
    "-xerror",
    "-y",
    "-i",
    source.name,
    "-vf",
    "select='gt(floor(n*143/157),floor((n-1)*143/157))',setpts=N/(24*TB)",
    "-af",
    "atempo=1.09722222222,apad,atrim=duration=6",
    "-c:v",
    "libx264",
    "-crf",
    "15",
    "-preset",
    "fast",
    "-threads",
    "3",
    "-pix_fmt",
    "yuv420p",
    "-c:a",
    "aac",
    "-b:a",
    "192k",
    "-movflags",
    "+faststart",
    dest.name,
]
subprocess.run(cmd, cwd=source.parent, check=True)
record = {
    "input_sha256": meta["sha256"],
    "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
    "output": dest.name,
    "command": cmd,
    "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[
        0
    ],
}
(root / "logs" / f"{dest.stem}.json").write_text(json.dumps(record, indent=2) + "\n")

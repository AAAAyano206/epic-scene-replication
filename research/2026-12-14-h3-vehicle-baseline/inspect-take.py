"""Decode both streams, retain timed samples, and flag possible cuts. Requires FFmpeg and ffprobe."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
seed = sys.argv[1]
if not re.fullmatch(r"(?:[bc]-)?[0-9]+(?:-6s)?", seed):
    sys.exit("Invalid take identifier")
(HERE / "shots").mkdir(exist_ok=True)
video = HERE / "outputs" / f"{seed}.mp4"
record = json.loads((HERE / "logs" / f"{seed}.json").read_text())
if hashlib.sha256(video.read_bytes()).hexdigest() != record["sha256"]:
    sys.exit("Video does not match receipt")
meta = json.loads(
    subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(video),
        ]
    )
)
v, a = [
    next(s for s in meta["streams"] if s["codec_type"] == kind)
    for kind in ("video", "audio")
]
info = {
    k: v[k]
    for k in [
        "width",
        "height",
        "duration",
        "nb_frames",
        "avg_frame_rate",
        "codec_name",
        "pix_fmt",
    ]
}
info.update(
    audio={k: a[k] for k in ["duration", "sample_rate", "channels", "codec_name"]}
)
ff = ["ffmpeg", "-nostdin", "-hide_banner", "-xerror", "-i", str(video)]
check = subprocess.run(
    ff
    + [
        "-vf",
        "scdet=threshold=8,metadata=print:key=lavfi.scd.score",
        "-af",
        "volumedetect",
        "-f",
        "null",
        "-",
    ],
    capture_output=True,
    text=True,
    check=True,
)
scores = [float(m) for m in re.findall(r"lavfi.scd.score=([0-9.]+)", check.stderr)]
if len(scores) != int(v["nb_frames"]):
    sys.exit("Incomplete frame analysis")
info.update(
    scd_peak=max(scores),
    scd_peak_frame=scores.index(max(scores)),
    cut_candidates=[i for i, x in enumerate(scores) if x >= 8.0],
)
for key in ("mean_volume", "max_volume"):
    info["audio"][key + "_db"] = float(
        re.search(key + r": ([-0-9.]+) dB", check.stderr)[1]
    )
print(seed, info)
(HERE / "logs" / f"{seed}-check.json").write_text(json.dumps(info, indent=2) + "\n")
# Half-second samples and a denser ending, including the final frame. Full frame sheets are local QC files only.
frames = [0, 12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 132, 138, 140, 143]
if len(scores) != 144:
    frames = [round(i * (len(scores) - 1) / 143) for i in frames]
pick = "+".join(f"eq(n\\,{n})" for n in frames)
subprocess.run(
    ff
    + [
        "-loglevel",
        "error",
        "-y",
        "-an",
        "-vf",
        f"select={pick},scale=448:256,tile=3x5:padding=3:color=0x151515",
        "-frames:v",
        "1",
        "-q:v",
        "2",
        "-update",
        "1",
        str(HERE / "shots" / f"{seed}.jpg"),
    ],
    check=True,
)
subprocess.run(
    ff
    + [
        "-loglevel",
        "error",
        "-y",
        "-an",
        "-vf",
        "scale=252:144,tile=6x6:padding=2:color=0x151515",
        "-fps_mode",
        "passthrough",
        "-q:v",
        "3",
        str(HERE / "outputs" / f"{seed}-sheet-%02d.jpg"),
    ],
    check=True,
)

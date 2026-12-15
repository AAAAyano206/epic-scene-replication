"""Cut between real 3-D cameras on the same time axis. Keep frame numbers unaltered."""

import json
import subprocess
import sys
from pathlib import Path

base = Path("research/2026-12-14-harbor-motion")
dest = base / "outputs"
mode = sys.argv[1]
if mode == "edit":
    timeline = [
        (0, "direct"),
        (25, "tail"),
        (38, "direct"),
        (52, "pursuit"),
        (76, "direct"),
        (104, "tail"),
        (124, "direct"),
    ]
    soundtrack = "direct"
elif mode == "incident":
    timeline = [(0, "impact"), (23, "side"), (39, "impact"), (90, "high")]
    soundtrack = "incident"
else:
    raise ValueError(mode)
frames = dest / (mode + "-sequence")
frames.mkdir(parents=True, exist_ok=True)
for i in range(144):
    source = [name for start, name in timeline if start <= i][-1]
    file = f"{i:04d}.png"
    input_path = dest / source / file
    assert input_path.exists(), input_path
    link = frames / file
    if link.is_symlink():
        link.unlink()
    link.symlink_to(Path("..") / source / file)
(base / "logs" / (mode + "-timeline.json")).write_text(
    json.dumps(timeline, indent=2) + "\n"
)
subprocess.run(
    [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-framerate",
        "24",
        "-i",
        str(frames / "%04d.png"),
        "-i",
        str(dest / (soundtrack + "-foley.wav")),
        "-vf",
        "scale=out_color_matrix=bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "14",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-t",
        "6",
        str(dest / (mode + "-6s.mp4")),
    ],
    check=True,
)

"""Mux the 160-frame secondary-glass inspection with its 120 Hz sound clock."""

from __future__ import annotations

from pathlib import Path
import subprocess as sp

from review import sheet


ROOT = Path(__file__).resolve().parents[1]
START = 1176
END = 1336
SAMPLES_PER_SLOW_FRAME = 2000


sp.run(
    [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-y",
        "-i",
        ROOT / "screen/grains.mp4",
        "-i",
        ROOT / "sound/slow.m4a",
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "220k",
        "-af",
        (
            f"atrim=start_sample={START * SAMPLES_PER_SLOW_FRAME}:"
            f"end_sample={END * SAMPLES_PER_SLOW_FRAME},asetpts=PTS-STARTPTS,"
            "afade=in:d=0.055,afade=out:st=6.55:d=0.116667"
        ),
        "-movflags",
        "+faststart",
        ROOT / "outputs/grains.mp4",
    ],
    check=True,
)

sheet(
    ROOT / "outputs/grains.mp4",
    [0, 12, 20, 29, 42, 58, 67, 72, 78, 88, 116, 159],
    476,
    3,
    ROOT / "evidence/grains.jpg",
)

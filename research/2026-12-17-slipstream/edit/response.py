"""Mux and contact-sheet the continuous five-times-slow passenger-side rig."""

from __future__ import annotations

import json
import subprocess as sp
from fractions import Fraction
from pathlib import Path

from review import sheet


ROOT = Path(__file__).resolve().parents[1]
START = 1080
END = 1560
FRAMES = END - START


def main() -> None:
    source = ROOT / "screen/response.mp4"
    output = ROOT / "outputs/response.mp4"
    source_meta = json.loads(
        sp.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", source])
    )["streams"]
    video = next(stream for stream in source_meta if stream["codec_type"] == "video")
    assert Fraction(video["r_frame_rate"]) == 24 and int(video["nb_frames"]) == FRAMES
    assert abs(float(video["duration"]) - FRAMES / 24) < 0.001
    sp.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-y",
            "-i",
            source,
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
            "226k",
            "-af",
            (
                f"atrim=start_sample={START * 2000}:end_sample={END * 2000},"
                f"asetpts=PTS-STARTPTS,afade=in:d=0.055,"
                f"afade=out:st={FRAMES / 24 - 0.11}:d=0.11"
            ),
            "-movflags",
            "+faststart",
            output,
        ],
        check=True,
    )
    output_meta = json.loads(
        sp.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", output])
    )["streams"]
    assert int(output_meta[0]["nb_frames"]) == FRAMES
    audio = next(stream for stream in output_meta if stream["codec_type"] == "audio")
    assert int(audio["sample_rate"]) == 48_000 and int(audio["channels"]) == 2
    assert abs(float(audio["duration"]) - FRAMES / 24) < 0.001
    sheet(
        output,
        [0, 32, 44, 90, 132, 148, 213, 220, 270, 322, 398, 479],
        464,
        3,
        ROOT / "evidence/response.jpg",
    )


if __name__ == "__main__":
    main()

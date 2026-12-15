"""Check native MP4 integrity. Conform endpoint-only renders and make review grids without cropping."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def review(movie):
    probe = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name,width,height,nb_frames,avg_frame_rate,duration,channels,sample_rate",
                "-of",
                "json",
                str(movie),
            ]
        )
    )
    streams = {s["codec_type"]: s for s in probe["streams"]}
    v = streams["video"]
    if (v["width"], v["height"], v["avg_frame_rate"]) != (1344, 768, "24/1"):
        raise ValueError("Unexpected frame geometry")
    check = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-xerror",
            "-i",
            str(movie),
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
    scores = [float(i) for i in re.findall(r"lavfi.scd.score=([0-9.]+)", check.stderr)]
    if len(scores) != int(v["nb_frames"]):
        raise ValueError("Frame check incomplete")
    streams["cut_candidates"] = [i for i, val in enumerate(scores) if val >= 8]
    streams["peak_scd"] = max(scores)
    streams["audio"]["peak_db"] = float(
        re.search(r"max_volume: ([-0-9.]+) dB", check.stderr)[1]
    )
    streams["sha256"] = checksum(movie)
    return streams


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("name")
    args = ap.parse_args()
    name = args.name
    d = args.folder
    if not re.fullmatch("[a-z][a-z0-9-]*", name):
        ap.error("Invalid take name")
    src = d / "outputs" / f"{name}.mp4"
    receipt = json.loads((d / "logs" / f"{name}.json").read_text())
    if checksum(src) != receipt["sha256"]:
        raise ValueError("Media hash mismatch")
    info = {"source": review(src)}
    video = src
    if int(info["source"]["video"]["nb_frames"]) == 158:
        video = src.with_stem(name + "-6s")
        if not video.exists():
            # R01's deployment algorithm retains both endpoints and emits 144 frames.
            tmp = video.with_suffix(".part.mp4")
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-nostdin",
                    "-xerror",
                    "-y",
                    "-i",
                    str(src),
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
                    str(tmp),
                ],
                check=True,
            )
            tmp.replace(video)
        info["display"] = review(video)
    else:
        info["display"] = info["source"]
    display = info["display"]
    if int(display["video"]["nb_frames"]) != 144 or any(
        abs(float(display[k]["duration"]) - 6) > 0.005 for k in ("video", "audio")
    ):
        raise ValueError("Unexpected presentation duration")
    info["video"] = video.name
    print(name, video.name, display["cut_candidates"], display["audio"]["peak_db"])
    (d / "logs" / f"{name}-review.json").write_text(json.dumps(info, indent=2) + "\n")
    (d / "shots").mkdir(exist_ok=True)
    indices = [0, 12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 132, 138, 140, 143]
    select = "+".join(f"eq(n\\,{i})" for i in indices)
    for filt, target in [
        (
            f"select={select},scale=448:256,tile=3x5:padding=3",
            d / "shots" / f"{name}.jpg",
        ),
        ("scale=140:80,tile=12x12:padding=2", d / "outputs" / f"{name}-all.jpg"),
    ]:
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-y",
                "-i",
                str(video),
                "-an",
                "-vf",
                filt,
                "-frames:v",
                "1",
                "-q:v",
                "2",
                "-update",
                "1",
                str(target),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()

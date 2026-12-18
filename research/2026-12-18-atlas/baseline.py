"""Cut the approved edit and witness to the identical world clock. Verify every video frame."""

import hashlib
import json
import subprocess as sp
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "2026-12-17-switchyard"
OUT = HERE / "outputs"
OUT.mkdir(exist_ok=True)
FF = ["ffmpeg", "-v", "error", "-nostdin", "-threads", "3", "-filter_threads", "2"]


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def decoded(path, start):
    data = sp.check_output(
        FF
        + [
            "-i",
            path,
            "-vf",
            f"trim=start_frame={start}:end_frame={start + 96}",
            "-an",
            "-pix_fmt",
            "yuv420p",
            "-f",
            "framemd5",
            "-",
        ]
    ).decode()
    return [
        s.split(",")[-1].strip() for s in data.splitlines() if not s.startswith("#")
    ]


def make(source, name, start):
    src = SRC / "outputs" / source
    dst = OUT / name
    sp.run(
        FF
        + [
            "-y",
            "-i",
            src,
            "-vf",
            f"trim=start_frame={start}:end_frame={start + 96},setpts=PTS-STARTPTS",
            "-af",
            f"atrim=start_sample={start * 2000}:end_sample={(start + 96) * 2000},asetpts=PTS-STARTPTS",
            "-map_metadata",
            "0",
            "-metadata",
            "title=Switchyard | " + name + " | 51-55 s",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-preset",
            "fast",
            "-crf",
            "0",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-movflags",
            "+faststart",
            dst,
        ],
        check=True,
    )
    a, b = decoded(src, start), decoded(dst, 0)
    assert a == b and len(a) == 96
    streams = json.loads(
        sp.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", dst])
    )["streams"]
    v, s = streams
    assert (v["width"], v["height"], v["r_frame_rate"], v["nb_frames"]) == (
        1344,
        588,
        "24/1",
        "96",
    )
    assert (
        all(float(t["duration"]) == 4 for t in streams) and s["sample_rate"] == "48000"
    )
    return {
        "source": source,
        "source_sha256": sha(src),
        "start_frame": start,
        "file": name,
        "sha256": sha(dst),
        "matching_yuv_frames": len(a),
        "seconds": 4,
        "fps": 24,
        "size": [1344, 588],
        "audio_hz": 48000,
    }


if __name__ == "__main__":
    cuts = json.loads((SRC / "evidence/cut-list.json").read_text())
    assert any(
        c["view"] == "master" and c["first"] <= 1224 and c["end"] >= 1320 for c in cuts
    )
    info = {
        "world_time_s": [51, 55],
        "clips": [
            make("switchyard.mp4", "base.mp4", 1224),
            make("witness.mp4", "low.mp4", 12),
        ],
    }
    (HERE / "baseline.json").write_text(json.dumps(info, indent=2) + "\n")

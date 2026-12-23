"""Build synchronized W2/100/090 comparisons and measurable evidence."""

from __future__ import annotations

import hashlib
import json
import subprocess as sp
from pathlib import Path

import cv2 as cv
import numpy as np

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
OUT = HERE / "outputs"


def command(*args: str) -> None:
    sp.run(args, check=True)


def decode(path: Path) -> list[np.ndarray]:
    cap = cv.VideoCapture(str(path)); frames = []
    while True:
        ok, frame = cap.read()
        if not ok: break
        frames.append(frame)
    cap.release(); return frames


def trim(name: str) -> Path:
    target = OUT / f"cosmos-{name}.mp4"
    command("ffmpeg", "-v", "error", "-y", "-i", str(HERE / f"raw-{name}.mp4"),
            "-vf", "crop=832:386:0:47", "-frames:v", "120", "-an", "-c:v", "libx264",
            "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target))
    return target


def hstack(sources: list[Path], target: Path) -> None:
    args = ["ffmpeg", "-v", "error", "-y"]
    for source in sources: args += ["-i", str(source)]
    args += ["-filter_complex", f"{''.join(f'[{i}:v]' for i in range(len(sources)))}hstack=inputs={len(sources)}",
             "-frames:v", "120", "-an", "-c:v", "libx264", "-crf", "16", "-preset", "fast",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target)]
    command(*args)


def slow(source: Path) -> None:
    target = source.with_name(source.stem + "-slow.mp4")
    command("ffmpeg", "-v", "error", "-y", "-i", str(source), "-vf", "setpts=5*PTS", "-r", "6",
            "-an", "-c:v", "libx264", "-crf", "15", "-preset", "fast", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(target))


def delta(left: Path, right: Path) -> dict:
    a, b = decode(left), decode(right); assert len(a) == len(b) == 120
    values = np.array([cv.absdiff(x, y).mean() for x, y in zip(a, b)])
    pixels = np.array([np.count_nonzero(cv.absdiff(x, y)) for x, y in zip(a, b)])
    return {"mean_abs_pixel": round(float(values.mean()), 6), "max_frame_mean_abs": round(float(values.max()), 6),
            "max_frame": int(values.argmax()), "changed_frames": int(np.count_nonzero(pixels)),
            "first_changed_frame": int(np.flatnonzero(pixels)[0]) if pixels.any() else None,
            "max_changed_values": int(pixels.max())}


def main() -> None:
    OUT.mkdir(exist_ok=True)
    w100, w090 = trim("100"), trim("090")
    w2 = ROOT / "research/2026-12-23-forge/world2/outputs/world.mp4"
    pairs = {
        "w2-vs-native-100.mp4": [w2, w100],
        "native-100-vs-090.mp4": [w100, w090],
        "w2-native100-090.mp4": [w2, w100, w090],
    }
    for name, sources in pairs.items():
        target = OUT / name; hstack(sources, target); slow(target)
    slow(w100); slow(w090)

    # An amplified difference view makes sub-pixel changes visible without
    # altering either candidate.  Black means the generated pixels agree.
    a, b = decode(w100), decode(w090)
    writer = sp.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", "832x386", "-r", "30", "-i", "-", "-an", "-c:v", "libx264", "-crf", "12",
        "-preset", "fast", "-pix_fmt", "yuv420p", str(OUT / "difference-100-090-x8.mp4")], stdin=sp.PIPE)
    for x, y in zip(a, b):
        diff = np.clip(cv.absdiff(x, y).astype(np.float32) * 8, 0, 255).astype(np.uint8)
        assert writer.stdin is not None; writer.stdin.write(diff.tobytes())
    assert writer.stdin is not None; writer.stdin.close(); assert writer.wait() == 0

    controls = HERE / "controls"
    evidence = {
        "question": "Can Cosmos preserve native 30 Hz sampling and a 10% roof-feedback perturbation?",
        "control_w2_vs_native_100": delta(ROOT / "research/2026-12-23-forge/world2/controls/depth.mp4", controls / "depth-100.mp4"),
        "control_native_100_vs_090": delta(controls / "depth-100.mp4", controls / "depth-090.mp4"),
        "output_w2_vs_native_100": delta(w2, w100),
        "output_native_100_vs_090": delta(w100, w090),
        "files": {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in OUT.glob("*.mp4")},
        "limits": ["Pixel differences do not establish physical correctness or perceptual preference.",
                   "The depth control is 8-bit H.264; physical differences smaller than one code value can disappear."],
    }
    (HERE / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps({k: v for k, v in evidence.items() if k.startswith(("control_", "output_"))}, indent=2))


if __name__ == "__main__":
    main()

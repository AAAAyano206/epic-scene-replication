"""Build prefix-matched controls without changing any generated output pixels."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess as sp

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parents[1]
SOURCE = HERE.parent / "g30-local" / "inputs"


def decode(path: Path) -> np.ndarray:
    cap = cv.VideoCapture(str(path))
    assert cap.isOpened()
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    assert len(frames) == 129
    return np.asarray(frames)


def encode(frames: np.ndarray, path: Path) -> None:
    proc = sp.Popen(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
            "-pix_fmt", "bgr24", "-s", "832x480", "-r", "30", "-i", "-",
            "-an", "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
            "-qp", "0", "-g", "1", "-pix_fmt", "yuv444p", "-movflags", "+faststart",
            str(path),
        ],
        stdin=sp.PIPE,
    )
    proc.stdin.write(frames.tobytes())
    proc.stdin.close()
    assert proc.wait() == 0
    assert np.array_equal(frames, decode(path))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prefix", type=int, action="append", required=True)
    args = parser.parse_args()
    assert all(50 <= value <= 100 for value in args.prefix)
    inputs = HERE / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    base = decode(SOURCE / "base.mp4")
    local = decode(SOURCE / "local.mp4")
    manifest = {
        "source_base_sha256": sha(SOURCE / "base.mp4"),
        "source_local_sha256": sha(SOURCE / "local.mp4"),
        "original_first_difference": int(np.flatnonzero(np.any(base != local, axis=(1, 2, 3)))[0]),
        "controls": {},
    }
    for prefix in sorted(set(args.prefix)):
        control = local.copy()
        control[:prefix] = base[:prefix]
        path = inputs / f"prefix-{prefix}.mp4"
        encode(control, path)
        changed = np.flatnonzero(np.any(base != control, axis=(1, 2, 3)))
        assert len(changed) and int(changed[0]) >= prefix
        manifest["controls"][str(prefix)] = {
            "sha256": sha(path),
            "first_difference": int(changed[0]),
            "different_frames": int(len(changed)),
            "different_pixels": int(np.any(base != control, axis=3).sum()),
        }
    (HERE / "controls.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()

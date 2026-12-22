"""Measure local public reference clips without modifying or uploading them."""
from pathlib import Path
import hashlib, json, subprocess, sys
import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
PRIVATE = ROOT / ".runtime/stanchion/plates"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect(path: Path) -> dict:
    metadata = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration,size:stream=codec_name,width,height,r_frame_rate",
        "-of", "json", str(path)
    ]))
    cap = cv.VideoCapture(str(path))
    count = 0
    gray_a = None
    motion = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        count += 1
        if (count-1)%5:
            continue
        gray_b = cv.resize(cv.cvtColor(frame, cv.COLOR_BGR2GRAY), (320, 180))
        if gray_a is None:
            gray_a = gray_b
            continue
        flow = cv.calcOpticalFlowFarneback(
            gray_a, gray_b, None, 0.5, 3, 19, 3, 5, 1.2, 0
        )
        motion.append(float(np.median(np.linalg.norm(flow, axis=2))))
        gray_a = gray_b
    cap.release()
    return {
        "file": path.name,
        "sha256": sha256(path),
        "decoded_frames": count,
        "format": metadata["format"],
        "streams": metadata["streams"],
        "median_dense_flow_px": float(np.median(motion)) if motion else 0.0,
        "p90_dense_flow_px": float(np.percentile(motion, 90)) if motion else 0.0,
    }


def main() -> None:
    files = [
        PRIVATE / "suv-rollover.webm",
        PRIVATE / "egm-rollover.webm",
        PRIVATE / "mumbai-street.webm",
    ]
    result = {path.stem: inspect(path) for path in files}
    output = Path(__file__).with_name("measurements.json")
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

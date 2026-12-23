"""Check whether the pinned first RGB frame changes the generated appearance."""
from pathlib import Path
import json

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parents[1]
SOURCE = HERE.parent / "g41-bridge" / "outputs" / "street-c.mp4"


def first(path: Path) -> np.ndarray:
    cap = cv.VideoCapture(str(path))
    ok, frame = cap.read()
    cap.release()
    assert ok
    return frame


def histogram(frame: np.ndarray) -> np.ndarray:
    hsv = cv.cvtColor(frame, cv.COLOR_BGR2HSV)
    value = cv.calcHist([hsv], [0, 1], None, [36, 32], [0, 180, 0, 256])
    return cv.normalize(value, value).flatten()


source = first(SOURCE)
strict = first(HERE / "runs" / "strict-base.mp4")[47:433]
pinned = first(HERE / "runs" / "pinned-base.mp4")[47:433]
source = cv.resize(source, (832, 386), interpolation=cv.INTER_AREA)
h = [histogram(frame) for frame in (source, strict, pinned)]
result = {
    "source_video_sha256": __import__("hashlib").sha256(SOURCE.read_bytes()).hexdigest(),
    "source_frame": 0,
    "hsv_histogram_correlation": {
        "street_to_strict": float(cv.compareHist(h[0], h[1], cv.HISTCMP_CORREL)),
        "street_to_pinned": float(cv.compareHist(h[0], h[2], cv.HISTCMP_CORREL)),
        "strict_to_pinned": float(cv.compareHist(h[1], h[2], cv.HISTCMP_CORREL)),
    },
    "mean_luma": {
        name: float(cv.cvtColor(frame, cv.COLOR_BGR2GRAY).mean())
        for name, frame in zip(("street", "strict", "pinned"), (source, strict, pinned))
    },
    "limitations": [
        "Histogram correlation checks global color distribution and cannot prove geometric identity.",
        "The source and Cosmos frames use different generators and resolutions.",
    ],
}
(HERE / "evidence" / "appearance.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))

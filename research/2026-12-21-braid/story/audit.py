"""Find exact and near-repeated non-adjacent one-second samples."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2 as cv
import numpy as np


def dhash(frame: np.ndarray) -> np.ndarray:
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    tiny = cv.resize(gray, (17, 16), interpolation=cv.INTER_AREA)
    return (tiny[:, 1:] >= tiny[:, :-1]).reshape(-1)


def main() -> None:
    movie = Path(sys.argv[1])
    output = Path(sys.argv[2])
    seconds = int(sys.argv[3]) if len(sys.argv) > 3 else 300
    cap = cv.VideoCapture(str(movie), cv.CAP_FFMPEG, [cv.CAP_PROP_N_THREADS, 2])
    assert cap.isOpened() and abs(cap.get(cv.CAP_PROP_FPS) - 24) < 0.01
    samples = []
    for second in range(seconds):
        cap.set(cv.CAP_PROP_POS_FRAMES, second * 24)
        ok, frame = cap.read()
        assert ok, second
        samples.append(dhash(frame))
    cap.release()
    bits = np.asarray(samples, dtype=bool)
    pairs = []
    for left in range(len(bits)):
        distance = np.count_nonzero(bits[left + 6:] != bits[left], axis=1)
        for offset in np.where(distance <= 3)[0]:
            right = left + 6 + int(offset)
            pairs.append({"left_seconds": left, "right_seconds": right, "hamming": int(distance[offset])})
    report = {
        "method": "17x16 grayscale difference hash at one sample per second; compare samples at least six seconds apart",
        "threshold": "Hamming distance <= 3 of 256 bits",
        "samples": len(samples),
        "near_repeat_pairs": pairs,
        "interpretation": "A low hash distance is a review candidate, not proof that a shot was reused. No pairs means no coarse near-repeat at this sampling rate.",
    }
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"samples": len(samples), "near_repeat_pairs": len(pairs)}))


if __name__ == "__main__":
    main()

"""Build a contact sheet of the accepted measured contribution."""
from __future__ import annotations

import sys
from pathlib import Path

import cv2 as cv
import numpy as np

from grade import compose


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    runtime = root.parent / ".runtime"
    destination = Path(sys.argv[1])
    frames = [int(value) for value in sys.argv[2:]]
    camera = np.load(root / "2026-12-18-slipway/solve/camera.npz")
    rows = []
    for frame in frames:
        raw = cv.imread(str(runtime / f"forge/rushes/{frame}.jpg"))
        dist = cv.imread(str(runtime / f"forge/rushes/depth/z{frame}.png"), -1)
        data = cv.imread(str(runtime / f"foundry/street/final/{frame}.png"), -1)
        dep = cv.imread(str(runtime / f"foundry/street/final/{frame}.depth.png"), -1)
        local = frame - 6120
        after, stats = compose(frame, raw, dist.astype(np.float32) * (650.0 / 65535.0),
                               camera["world"][local],
                               float(camera["lens"][local]) * 1344.0 / 36.0,
                               data, dep.astype(np.float32) * (650.0 / 65535.0))
        delta = cv.absdiff(raw, after)
        delta = cv.applyColorMap(np.clip(delta.mean(axis=2) * 7.0, 0, 255).astype(np.uint8),
                                 cv.COLORMAP_INFERNO)
        triplet = np.hstack([raw, after, delta])
        label = f"{frame}  accepted={stats['fraction']:.3f}  weight={stats['weight']:.3f}"
        cv.putText(triplet, label, (14, 31), cv.FONT_HERSHEY_SIMPLEX, .72, (0, 0, 0), 4, cv.LINE_AA)
        cv.putText(triplet, label, (14, 31), cv.FONT_HERSHEY_SIMPLEX, .72, (91, 239, 255), 1, cv.LINE_AA)
        rows.append(cv.resize(triplet, (1008, 147), interpolation=cv.INTER_AREA))
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not cv.imwrite(str(destination), np.vstack(rows), [cv.IMWRITE_JPEG_QUALITY, 95]):
        raise RuntimeError(destination)


if __name__ == "__main__":
    main()

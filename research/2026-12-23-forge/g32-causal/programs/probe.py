"""Measure temporal leakage and select one causal prefix from two real generations."""
from pathlib import Path
import hashlib
import json

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parents[1]
BASE = HERE.parent / "g30-local" / "runs" / "base.mp4"
TARGET = 50


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frames(path: Path) -> np.ndarray:
    cap = cv.VideoCapture(str(path))
    assert cap.isOpened() and int(cap.get(cv.CAP_PROP_FRAME_COUNT)) == 129
    images = []
    for _ in range(120):
        ok, image = cap.read()
        assert ok
        images.append(image[47:433])
    cap.release()
    return np.asarray(images)


def main() -> None:
    base = frames(BASE)
    controls = json.loads((HERE / "controls.json").read_text())
    rows = []
    for prefix in (62, 70):
        path = HERE / "runs" / f"prefix-{prefix}.mp4"
        image = frames(path)
        delta = np.abs(image.astype(np.int16) - base.astype(np.int16))
        changed = np.any(delta, axis=(1, 2, 3))
        first = int(np.flatnonzero(changed)[0])
        rows.append(
            {
                "prefix": prefix,
                "input_first_difference": controls["controls"][str(prefix)]["first_difference"],
                "output_first_difference": first,
                "lookahead": prefix - first,
                "pre_target_mae": float(delta[:TARGET].mean()),
                "landing_mae": float(delta[49:68].mean()),
                "slide_mae": float(delta[68:].mean()),
                "output_sha256": sha(path),
                "frame_mae": delta.mean(axis=(1, 2, 3)).tolist(),
            }
        )
    horizon = int(round(float(np.median([row["lookahead"] for row in rows]))))
    selected = TARGET + horizon
    # A model can look farther into the future than either probe spacing. The
    # third run deliberately lies outside the two probes when that is what the
    # measured horizon predicts.
    assert 70 < selected <= 100
    report = {
        "target_output_frame": TARGET,
        "probe": rows,
        "median_lookahead": horizon,
        "selected_prefix": selected,
        "selection_rule": "target output frame plus median measured lookahead",
    }
    (HERE / "probe.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

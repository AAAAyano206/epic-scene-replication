"""Create visual and numeric evidence for the prepared measured city layer."""
from pathlib import Path
import json

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / ".runtime/braid/city"
EVIDENCE = ROOT / "research/2026-12-21-braid/evidence"


def main() -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    tiles = []
    for frame in [0, 70, 140, 280, 420, 560, 689]:
        rgba = cv.imread(str(RUN / "frames" / f"{frame:04d}.png"), cv.IMREAD_UNCHANGED)
        alpha = rgba[..., 3:4].astype(np.float32) / 255.0
        checker = np.full_like(rgba[..., :3], 96)
        view = np.rint(rgba[..., :3] * alpha + checker * (1.0 - alpha)).astype(np.uint8)
        view = cv.resize(view, (448, 208), interpolation=cv.INTER_AREA)
        cv.putText(view, f"frame {frame}", (8, 22), 0, 0.63, (30, 225, 255), 1, cv.LINE_AA)
        tiles.append(view)
    sheet = np.vstack((np.hstack(tiles[:4]), np.hstack(tiles[4:] + [np.zeros_like(tiles[0])])))
    cv.imwrite(str(EVIDENCE / "city-field.jpg"), sheet, [cv.IMWRITE_JPEG_QUALITY, 94])
    report = json.loads((RUN / "projection.json").read_text())
    compact = {key: report[key] for key in ("frames", "resolution", "retained_fraction_mean", "retained_fraction_min", "near_fraction_mean", "pinholes_filled", "placement_count", "limitations")}
    (EVIDENCE / "city.json").write_text(json.dumps(compact, indent=2) + "\n")


if __name__ == "__main__":
    main()

"""Measure whether new depth changes the intended underbody and preserves cables."""
from pathlib import Path
import hashlib
import json
import sys

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parents[1]
FORGE = HERE.parent
sys.path.insert(0, str(FORGE / "g25-world/programs"))
from measure import tracking_regions  # noqa: E402


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> np.ndarray:
    cap = cv.VideoCapture(str(path))
    assert cap.isOpened() and int(cap.get(cv.CAP_PROP_FRAME_COUNT)) == 129
    frames = []
    for _ in range(120):
        ok, image = cap.read()
        assert ok
        frames.append(image[47:433])
    cap.release()
    return np.asarray(frames)


def main() -> None:
    outputs = {name: read(HERE / "runs" / f"{name}.mp4") for name in ("a-plain", "a-chassis", "b-plain", "b-chassis")}
    masks = np.load(FORGE / "g33-parent/evidence/chassis.npz")["mask"]
    ids = np.load(FORGE / "world4/controls/geometry-100.npz")["ids"]
    regions = list(tracking_regions())
    rows = {}
    for label in ("a", "b"):
        plain, chassis = outputs[f"{label}-plain"], outputs[f"{label}-chassis"]
        series = []
        for frame in range(120):
            mechanical = cv.resize(masks[min(95, round(frame * 24 / 30))].astype("u1"), (832, 386), interpolation=cv.INTER_NEAREST) > 0
            _, car, background = regions[frame]
            cable = cv.resize((ids[frame] == 6).astype("u1"), (832, 386), interpolation=cv.INTER_NEAREST) > 0
            delta = cv.absdiff(plain[frame], chassis[frame]).mean(2)
            def average(mask: np.ndarray) -> float | None:
                return float(delta[mask].mean()) if mask.any() else None
            record = {"frame": frame, "chassis_mae": average(mechanical), "other_car_mae": average(car & ~mechanical), "background_mae": average(background)}
            for key, image in (("plain", plain[frame]), ("chassis", chassis[frame])):
                gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
                edges = cv.dilate(cv.Canny(gray, 35, 95), np.ones((5, 5), "u1")) > 0
                laplace = cv.Laplacian(gray, cv.CV_32F)
                record[f"{key}_chassis_edge"] = float(edges[mechanical].mean()) if mechanical.any() else None
                record[f"{key}_chassis_texture"] = float(laplace[mechanical].std()) if mechanical.any() else None
                record[f"{key}_cable_near_edge"] = float(edges[cable].mean()) if cable.sum() >= 8 else None
            series.append(record)
        def window(start: int, end: int) -> dict:
            selected = series[start:end]
            keys = [key for key in series[0] if key != "frame"]
            return {key: float(np.mean([row[key] for row in selected if row[key] is not None])) for key in keys}
        rows[label] = {"windows": {"roll": window(31, 50), "landing": window(50, 68), "slide": window(68, 120)}, "frames": series}
    records = {}
    for name in outputs:
        response = json.loads((HERE / "runs" / f"{name}.json").read_text())
        assert response["status"] == "completed" and response["output_sha256"] == sha(HERE / "runs" / f"{name}.mp4")
        records[name] = response
    result = {
        "model": "nvidia/Cosmos3-Nano-Sim-Transfer",
        "seed": 9653631,
        "records": records,
        "pairs": rows,
        "interpretation_limits": [
            "The projected chassis mask follows the physical parent and may not perfectly register a generated object.",
            "Edge and Laplacian measurements do not establish photorealism or correct mechanical identity.",
            "Cable-near-edge counts can include unrelated road or vehicle edges.",
        ],
    }
    (HERE / "analysis.json").write_text(json.dumps(result, indent=2) + "\n")
    for label in ("a", "b"):
        print(label, rows[label]["windows"]["landing"])


if __name__ == "__main__":
    main()

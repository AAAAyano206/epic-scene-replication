"""Compare temporal causality, localization, motion and detail on decoded model output."""
from pathlib import Path
import hashlib
import json
import sys

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parents[1]
FORGE = HERE.parent
sys.path.insert(0, str(FORGE / "g25-world" / "programs"))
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


def summarize(name: str, base: np.ndarray, image: np.ndarray, masks: list) -> dict:
    delta = np.abs(image.astype(np.int16) - base.astype(np.int16))
    gray = np.asarray([cv.cvtColor(frame, cv.COLOR_BGR2GRAY) for frame in image])
    base_gray = np.asarray([cv.cvtColor(frame, cv.COLOR_BGR2GRAY) for frame in base])
    rows = []
    for frame, (contact, car, background) in enumerate(masks):
        difference = delta[frame].mean(2)
        edge = cv.Canny(gray[frame], 35, 95)
        base_edge = cv.Canny(base_gray[frame], 35, 95)
        def average(mask: np.ndarray) -> float | None:
            return float(difference[mask].mean()) if mask.any() else None
        rows.append(
            {
                "frame": frame,
                "changed_pixels": int(np.count_nonzero(difference)),
                "full_mae": float(difference.mean()),
                "contact_mae": average(contact),
                "other_car_mae": average(car),
                "background_mae": average(background),
                "car_edge_ratio": float((edge[car] > 0).mean() / max((base_edge[car] > 0).mean(), 1e-8)) if car.any() else None,
                "car_texture_ratio": float(cv.Laplacian(gray[frame], cv.CV_32F)[car].std() / max(cv.Laplacian(base_gray[frame], cv.CV_32F)[car].std(), 1e-8)) if car.any() else None,
            }
        )
    def window(start: int, end: int) -> dict:
        group = rows[start:end]
        summary = {}
        for key in ("full_mae", "contact_mae", "other_car_mae", "background_mae", "car_edge_ratio", "car_texture_ratio"):
            values = [row[key] for row in group if row[key] is not None]
            summary[key] = float(np.mean(values)) if values else None
        return summary
    return {
        "name": name,
        "first_changed": next((row["frame"] for row in rows if row["changed_pixels"]), None),
        "windows": {
            "pre": window(0, 50),
            "landing": window(50, 68),
            "slide": window(68, 120),
        },
        "rows": rows,
    }


def main() -> None:
    probe = json.loads((HERE / "probe.json").read_text())
    chosen = int(probe["selected_prefix"])
    base = read(FORGE / "g30-local" / "runs" / "base.mp4")
    local = read(FORGE / "g30-local" / "runs" / "local.mp4")
    masks = list(tracking_regions())
    assert len(masks) == 120
    samples = [summarize("g30-local", base, local, masks)]
    for prefix in (62, 70, chosen):
        samples.append(summarize(f"prefix-{prefix}", base, read(HERE / "runs" / f"prefix-{prefix}.mp4"), masks))
    baseline = samples[0]
    calibrated = samples[-1]
    landing = calibrated["windows"]["landing"]
    baseline_landing = baseline["windows"]["landing"]
    response_ratio = landing["contact_mae"] / baseline_landing["contact_mae"]
    causal = {
        "target_frame": 50,
        "selected_prefix": chosen,
        "first_changed": calibrated["first_changed"],
        "precontact_clean": calibrated["first_changed"] is None or calibrated["first_changed"] >= 50,
        "landing_contact_response_ratio_vs_g30": response_ratio,
        "retains_half_landing_response": response_ratio >= 0.5,
        "background_to_contact_landing_ratio": landing["background_mae"] / max(landing["contact_mae"], 1e-8),
        "joint_pass": (calibrated["first_changed"] is None or calibrated["first_changed"] >= 50) and response_ratio >= 0.5,
    }
    result = {
        "model": "nvidia/Cosmos3-Nano-Sim-Transfer",
        "seed": 9652242,
        "base_sha256": sha(FORGE / "g30-local" / "runs" / "base.mp4"),
        "causal": causal,
        "samples": samples,
        "limitations": [
            "The prefix intervention removes real local depth changes during the frozen interval.",
            "A clean prefix therefore does not prove that the model learned causal dynamics.",
            "Edge and texture ratios are rendering diagnostics, not a photorealism score.",
        ],
    }
    (HERE / "analysis.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(causal, indent=2))


if __name__ == "__main__":
    main()

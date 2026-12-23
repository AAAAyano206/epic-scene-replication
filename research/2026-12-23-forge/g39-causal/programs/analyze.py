"""Measure paired causal response, structure and texture for two attention blocks."""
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


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pair(label: str, base_name: str, local_name: str, masks: list) -> dict:
    base_path = HERE / "runs" / f"{base_name}.mp4"
    local_path = HERE / "runs" / f"{local_name}.mp4"
    base, local = read(base_path), read(local_path)
    delta = np.abs(local.astype(np.int16) - base.astype(np.int16)).mean(3)
    rows = []
    for frame, (contact, car, background) in enumerate(masks):
        def mean(mask: np.ndarray) -> float | None:
            return float(delta[frame][mask].mean()) if mask.any() else None
        base_gray = cv.cvtColor(base[frame], cv.COLOR_BGR2GRAY)
        local_gray = cv.cvtColor(local[frame], cv.COLOR_BGR2GRAY)
        rows.append({
            "frame": frame,
            "changed_pixels": int(np.count_nonzero(delta[frame])),
            "full_mae": float(delta[frame].mean()),
            "contact_mae": mean(contact),
            "other_car_mae": mean(car),
            "background_mae": mean(background),
            "base_edge": float((cv.Canny(base_gray, 35, 95)[car] > 0).mean()),
            "local_edge": float((cv.Canny(local_gray, 35, 95)[car] > 0).mean()),
            "base_texture": float(np.abs(cv.Laplacian(base_gray, cv.CV_32F))[car].mean()),
            "local_texture": float(np.abs(cv.Laplacian(local_gray, cv.CV_32F))[car].mean()),
        })

    def window(start: int, end: int) -> dict:
        selected = rows[start:end]
        keys = ("full_mae", "contact_mae", "other_car_mae", "background_mae", "base_edge", "local_edge", "base_texture", "local_texture")
        return {key: float(np.mean([row[key] for row in selected if row[key] is not None])) for key in keys}

    first = next((row["frame"] for row in rows if row["changed_pixels"]), None)
    landing = window(50, 68)
    return {
        "label": label,
        "base_sha256": sha(base_path),
        "local_sha256": sha(local_path),
        "first_changed": first,
        "precontact_clean": first is None or first >= 50,
        "windows": {"pre": window(0, 50), "landing": landing, "slide": window(68, 120)},
        "landing_locality": landing["background_mae"] / max(landing["contact_mae"], 1e-8),
        "rows": rows,
    }


def main() -> None:
    masks = list(tracking_regions())
    assert len(masks) == 120
    specs = [
        ("rollout-block-1", "base-1", "local-1"),
        ("rollout-block-2", "base-2", "local-2"),
        ("prefix-stable", "strict-base", "strict-local"),
        ("prefix-stable-plus-pinned-rgb", "pinned-base", "pinned-local"),
    ]
    samples = [pair(*spec, masks) for spec in specs if (HERE / "runs" / f"{spec[1]}.mp4").exists()]
    old = json.loads((FORGE / "g32-causal" / "analysis.json").read_text())["causal"]
    result = {
        "question": "Does reducing each clean-control attention block remove the pre-contact response without erasing landing and slide?",
        "model": "nvidia/Cosmos3-Nano-Sim-Transfer",
        "contact_frame": 50,
        "samples": samples,
        "historical_g32": old,
        "limitations": [
            "The paired test proves prefix invariance for these controls and seeds, not physical understanding.",
            "Changing attention block size is outside the checkpoint training recipe and may change appearance.",
            "Edge and texture measurements are diagnostics and are not a photorealism score.",
        ],
    }
    (HERE / "analysis.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({sample["label"]: {key: sample[key] for key in ("first_changed", "precontact_clean", "landing_locality")} for sample in samples}, indent=2))


if __name__ == "__main__":
    main()

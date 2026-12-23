"""Separate generated-latent causality from video-decoder temporal leakage."""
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
        assert ok and image.shape[:2] == (480, 832)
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

        rows.append({
            "frame": frame,
            "changed_pixels": int(np.count_nonzero(delta[frame])),
            "full_mae": float(delta[frame].mean()),
            "contact_mae": mean(contact),
            "other_car_mae": mean(car),
            "background_mae": mean(background),
        })

    def window(start: int, end: int) -> dict:
        selected = rows[start:end]
        keys = ("full_mae", "contact_mae", "other_car_mae", "background_mae")
        result = {}
        for key in keys:
            values = [row[key] for row in selected if row[key] is not None]
            result[key] = float(np.mean(values)) if values else None
        return result

    first = next((row["frame"] for row in rows if row["changed_pixels"]), None)
    landing = window(50, 68)
    return {
        "label": label,
        "base_sha256": sha(base_path),
        "local_sha256": sha(local_path),
        "first_changed": first,
        "prefix_0_48_clean": first is None or first >= 49,
        "before_condition_clean": first is None or first >= 50,
        "windows": {
            "pre": window(0, 49),
            "landing": landing,
            "slide": window(68, 120),
        },
        "landing_locality": landing["background_mae"]
        / max(landing["contact_mae"], 1e-8),
        "rows": rows,
    }


def main() -> None:
    masks = list(tracking_regions())
    assert len(masks) == 120
    evidence = HERE / "evidence"
    latent = {
        name: json.loads((evidence / f"{name}-latent.json").read_text())
        for name in (
            "full-base", "full-local", "causal-base", "causal-local",
            "zero-base", "zero-local",
        )
    }
    pixels = {
        name: json.loads((evidence / f"{name}-pixels.json").read_text())
        for name in ("zero-base", "zero-local")
    }
    assert latent["full-base"]["prefix_sha256"] == latent["full-local"]["prefix_sha256"]
    assert latent["causal-base"]["prefix_sha256"] == latent["causal-local"]["prefix_sha256"]
    assert latent["zero-base"]["prefix_sha256"] == latent["zero-local"]["prefix_sha256"]
    assert pixels["zero-base"]["prefix_sha256"] == pixels["zero-local"]["prefix_sha256"]
    samples = [
        pair("same-latent-prefix-full-decoder", "full-base", "full-local", masks),
        pair("same-latent-prefix-causal-decoder", "causal-base", "causal-local", masks),
        pair("same-raw-prefix-zero-lookahead-encoder", "zero-base", "zero-local", masks),
    ]
    result = {
        "question": "Does a separately decoded, byte-identical generated-latent prefix remove pre-contact pixel changes?",
        "model": "nvidia/Cosmos3-Nano-Sim-Transfer",
        "seed": 9654501,
        "control_first_changed": 50,
        "generated_latent_prefix_frames": 13,
        "decoded_prefix_pixel_stop_exclusive": 49,
        "raw_pixel_prefix_sha256": pixels["zero-base"]["prefix_sha256"],
        "samples": samples,
        "limitations": [
            "A byte-identical prefix establishes this pair's computation boundary, not general physical understanding.",
            "The causal decoder performs two VAE decodes and joins tensors at pixel frame 49; the seam needs visual review.",
            "The zero-lookahead pair captures a pre-encoder raw prefix hash, but not the full raw suffix tensor.",
            "Region errors diagnose response locality and are not a photorealism score.",
        ],
    }
    (HERE / "analysis.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({row["label"]: {
        "first_changed": row["first_changed"],
        "before_condition_clean": row["before_condition_clean"],
        "prefix_0_48_clean": row["prefix_0_48_clean"],
        "landing_locality": row["landing_locality"],
    } for row in samples}, indent=2))


if __name__ == "__main__":
    main()

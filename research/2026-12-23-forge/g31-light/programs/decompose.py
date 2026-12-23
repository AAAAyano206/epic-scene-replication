"""Material-aware intrinsic relighting in linear RGB.

The physical render supplies class and view-angle buffers.  The photographed
reference supplies class-level luminance distributions only.  No reference
pixels or screen-space patches are copied into the shot.
"""
from __future__ import annotations

import hashlib
import json
import subprocess as sp
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(1)
HERE = Path(__file__).resolve().parents[1]
FORGE = HERE.parent
SOURCE = FORGE / "g26-material/outputs/neutral-120.mp4"
OBS = FORGE / "g26-material/evidence/observations.json"
OUT = HERE / "outputs"
EVIDENCE = HERE / "evidence"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def srgb_to_linear(x: np.ndarray) -> np.ndarray:
    x = x.astype("f4") / 255.0
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    y = np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)
    return np.rint(y * 255).astype("u1")


def training_curves() -> dict[int, dict[str, float]]:
    data = json.loads(OBS.read_text())
    result = {}
    for material in range(1, 5):
        real = np.asarray([r["luma"] for r in data["real"] if r["group"] == material and not r["hold"]])
        source = np.asarray([v["luma"] for k, v in data["source"].items() if int(k.split("-")[0]) == material])
        assert len(real) and len(source)
        real_curve = np.median(real, 0)
        source_curve = np.median(source, 0)
        # The ratio controls reflectance contrast, while the median is held by
        # each frame's own illumination.  This prevents reference exposure from
        # becoming a global grade.
        ratio = np.ptp(real_curve[12:53]) / max(np.ptp(source_curve[12:53]), 1.0)
        result[material] = {
            "contrast": float(np.clip(ratio, 0.78, 1.38)),
            "real_iqr": float(np.ptp(real_curve[12:53])),
            "source_iqr": float(np.ptp(source_curve[12:53])),
        }
    return result


def transform(frame: np.ndarray, guide: dict, strength: float, curves: dict) -> np.ndarray:
    x, y = map(int, guide["pos"])
    roi = guide["roi"]
    tag = roi[..., 0]
    angle = roi[..., 1].astype("f4") / 255.0
    height, width = tag.shape
    source = frame[y:y + height, x:x + width]
    linear = srgb_to_linear(source[..., ::-1])
    luminance = np.maximum(linear @ np.array([0.2126, 0.7152, 0.0722], "f4"), 1e-5)
    log_luminance = np.log(luminance)
    # Bilateral low frequency is illumination.  The residual is material
    # reflectance and fine surface relief.  Both are derived from this shot.
    illumination = cv.bilateralFilter(log_luminance, 0, 0.18, 13)
    reflectance = log_luminance - illumination
    result = linear.copy()
    for material in range(1, 5):
        mask = (tag == material).astype("u1")
        if mask.sum() < 30:
            continue
        interior = cv.erode(mask, np.ones((5, 5), "u1"))
        if not interior.any():
            continue
        feather = cv.GaussianBlur(interior.astype("f4"), (0, 0), 1.15)
        coefficient = 1.0 + strength * (curves[material]["contrast"] - 1.0)
        rebuilt = illumination + reflectance * coefficient
        # View response is material specific.  It modulates only illumination
        # already present in the shot, never introduces an independent light.
        view = np.clip((angle - 0.46) / 0.44, 0, 1)
        if material in (1, 4):  # black and white painted panels
            specular = (view ** 5) * np.maximum(reflectance, 0) * (0.22 * strength)
            rebuilt += specular
        elif material == 2:  # glass, retain transmitted structure and reflections
            grazing = (1.0 - view) ** 3
            rebuilt += grazing * np.maximum(reflectance, 0) * (0.18 * strength)
            rebuilt -= view * 0.018 * strength
        elif material == 3:  # rough tyre rubber
            rebuilt -= np.maximum(reflectance, 0) * 0.24 * strength
            rebuilt += np.minimum(reflectance, 0) * 0.08 * strength
        target_luminance = np.exp(rebuilt)
        gain = np.clip(target_luminance / luminance, 0.72, 1.32)
        candidate = np.clip(linear * gain[..., None], 0, 1)
        alpha = (feather * strength)[..., None]
        result = result * (1 - alpha) + candidate * alpha
    output = frame.copy()
    output[y:y + height, x:x + width] = linear_to_srgb(result)[..., ::-1]
    return output


def encode(geometry: Path, name: str, strength: float, curves: dict) -> dict:
    capture = cv.VideoCapture(str(SOURCE))
    assert capture.get(cv.CAP_PROP_FRAME_COUNT) == 480 and capture.get(cv.CAP_PROP_FPS) == 120
    raw = sp.Popen(
        ["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", "1344x624", "-r", "120", "-i", "-", "-threads", "3", "-c:v", "libx264",
         "-crf", "9", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
         str(OUT / f"{name}-120.mp4")], stdin=sp.PIPE
    )
    changed = []
    for index in range(480):
        ok, frame = capture.read()
        assert ok
        with np.load(geometry / f"{index:03}.npz") as item:
            guide = {"roi": item["roi"], "pos": item["pos"]}
        output = transform(frame, guide, strength, curves)
        changed.append(float(cv.absdiff(frame, output).mean()))
        raw.stdin.write(output.tobytes())
    capture.release()
    raw.stdin.close()
    assert raw.wait() == 0
    for suffix, expression, fps in [
        ("", "select=not(mod(n\\,5)),setpts=N/(24*TB)", 24),
        ("-slow", "setpts=N/(30*TB)", 30),
    ]:
        sp.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(OUT / f"{name}-120.mp4"),
             "-vf", expression, "-r", str(fps), "-threads", "3", "-c:v", "libx264", "-crf", "14",
             "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
             str(OUT / f"{name}{suffix}.mp4")], check=True
        )
    return {"name": name, "strength": strength, "mean_rgb_change": float(np.mean(changed)),
            "max_rgb_change": float(np.max(changed))}


def main(geometry: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    curves = training_curves()
    runs = [encode(geometry, "light-a", 0.38, curves), encode(geometry, "light-b", 0.62, curves)]
    log = {"source": sha256(SOURCE), "observations": sha256(OBS), "curves": curves, "runs": runs,
           "principle": "linear RGB intrinsic decomposition; per-material reflectance contrast and view response"}
    (EVIDENCE / "decomposition.json").write_text(json.dumps(log, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

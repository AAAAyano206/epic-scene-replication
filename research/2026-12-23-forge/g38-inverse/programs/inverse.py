"""Relight the G37 measured wheel asset in linear light.

The source video remains the geometric and motion authority.  The guide is a
per-frame, image-space render of measured wheel parts.  We estimate a broad
incident-light field from the source frame, separate that from local surface
detail, and reconstruct only the guided pixels with material-specific
microfacet responses.  No photographed reference pixels are copied.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess as sp
import time
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(1)
ROOT = Path(__file__).resolve().parents[1]
FORGE = ROOT.parent
OBSERVATIONS = FORGE / "g26-material/evidence/observations.json"


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def srgb_to_linear(frame: np.ndarray) -> np.ndarray:
    x = frame.astype(np.float32) / 255.0
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(frame: np.ndarray) -> np.ndarray:
    x = np.clip(frame, 0.0, 1.0)
    y = np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1.0 / 2.4) - 0.055)
    return np.rint(y * 255.0).astype(np.uint8)


class Guides:
    """Accept either a compact npz or one npz per physical time."""

    def __init__(self, path: Path):
        self.path = path
        self.archive = None
        if path.is_file():
            self.archive = np.load(path, allow_pickle=False)
            self.keys = set(self.archive.files)
        else:
            self.keys = set()

    def __enter__(self) -> "Guides":
        return self

    def __exit__(self, *_: object) -> None:
        if self.archive is not None:
            self.archive.close()

    @staticmethod
    def _normalize(material: np.ndarray, angle: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
        material = material.astype(np.uint8)
        if angle is None:
            angle = np.full(material.shape, 128, np.uint8)
        elif np.issubdtype(angle.dtype, np.floating):
            angle = np.rint(np.clip(angle, 0.0, 1.0) * 255).astype(np.uint8)
        else:
            angle = angle.astype(np.uint8)
        assert material.shape == angle.shape
        return material, angle

    def frame(self, index: int) -> tuple[np.ndarray, np.ndarray]:
        if self.archive is not None:
            material_key = next((k for k in ("material", "parts", "class_id", "mask") if k in self.keys), None)
            assert material_key is not None, sorted(self.keys)
            count = self.archive[material_key].shape[0]
            assert count in (96, 480), count
            guide_index = index if count == 480 else index // 5
            material = self.archive[material_key][guide_index]
            angle_key = next((k for k in ("view_angle", "angle", "ndotv") if k in self.keys), None)
            angle = self.archive[angle_key][guide_index] if angle_key else None
            return self._normalize(material, angle)
        item = np.load(self.path / f"{index:03d}.npz", allow_pickle=False)
        try:
            if "material" in item:
                material = item["material"]
                angle = item["view_angle"] if "view_angle" in item else item.get("angle")
            else:
                roi = item["roi"]
                x, y = map(int, item["pos"])
                material = np.zeros((624, 1344), np.uint8)
                angle = np.zeros_like(material)
                height, width = roi.shape[:2]
                material[y:y + height, x:x + width] = roi[..., 0]
                angle[y:y + height, x:x + width] = roi[..., 1]
            return self._normalize(material, angle)
        finally:
            item.close()


def reference_fit() -> dict[str, float]:
    """Fit contrast and angular response from aggregate real-image samples."""
    record = json.loads(OBSERVATIONS.read_text())
    samples = record["real"]
    # Dark vehicle body is the closest available held-out appearance class for
    # tyre rubber.  Bright body and glass constrain bright metal reflections.
    curves: dict[int, np.ndarray] = {}
    angular: dict[int, float] = {}
    for group in range(1, 5):
        train = [np.asarray(row["luma"], np.float32) for row in samples if row["group"] == group and not row["hold"]]
        if not train:
            continue
        curves[group] = np.median(train, axis=0)
        near = [np.median(row["luma"]) for row in samples if row["group"] == group and not row["hold"] and row["normal"]]
        oblique = [np.median(row["luma"]) for row in samples if row["group"] == group and not row["hold"] and not row["normal"]]
        angular[group] = float(np.median(near) - np.median(oblique)) if near and oblique else 0.0
    dark_span = float(np.ptp(curves[1][8:57])) if 1 in curves else 30.0
    bright_span = float(np.ptp(curves[4][8:57])) if 4 in curves else 55.0
    return {
        "rubber_contrast": float(np.clip(dark_span / 45.0, 0.72, 1.18)),
        "metal_contrast": float(np.clip(bright_span / 60.0, 0.82, 1.32)),
        "dark_angular_delta": angular.get(1, 0.0),
        "bright_angular_delta": angular.get(4, 0.0),
    }


def relight(frame_bgr: np.ndarray, material: np.ndarray, angle_u8: np.ndarray,
            fit: dict[str, float], strength: float) -> tuple[np.ndarray, dict[str, float]]:
    assert frame_bgr.shape[:2] == material.shape == angle_u8.shape
    active = material > 0
    if not active.any():
        return frame_bgr, {"pixels": 0, "mean_change": 0.0, "boundary_change": 0.0,
                           "outside_preencode_max": 0}
    full_active = active.copy()
    # The broadest filter has sigma 17.5.  A 72 px context is sufficient while
    # avoiding two full-frame convolutions for a small moving underbody asset.
    yy, xx = np.nonzero(active)
    x0, x1 = max(0, int(xx.min()) - 72), min(frame_bgr.shape[1], int(xx.max()) + 73)
    y0, y1 = max(0, int(yy.min()) - 72), min(frame_bgr.shape[0], int(yy.max()) + 73)
    full_frame = frame_bgr
    frame_bgr = frame_bgr[y0:y1, x0:x1]
    material = material[y0:y1, x0:x1]
    angle_u8 = angle_u8[y0:y1, x0:x1]
    active = material > 0
    rgb = srgb_to_linear(frame_bgr[..., ::-1])
    luminance = np.maximum(rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32), 1e-5)
    log_luma = np.log(luminance)
    # A 35 px low-pass estimates broad incident light.  Surface detail is the
    # logarithmic residual and remains attached to the moving part.
    incident_log = cv.GaussianBlur(log_luma, (0, 0), 17.5, borderType=cv.BORDER_REFLECT101)
    detail = log_luma - incident_log
    incident_rgb = cv.GaussianBlur(rgb, (0, 0), 17.5, borderType=cv.BORDER_REFLECT101)
    ndotv = np.clip(angle_u8.astype(np.float32) / 255.0, 0.035, 1.0)
    result = rgb.copy()
    # G37 currently uses 1 for measured steel, exhaust and suspension.  Classes
    # 2 and 3 are reserved for future tyre and dark-hub buffers.
    classes = sorted(int(k) for k in np.unique(material) if k)
    for class_id in classes:
        mask = material == class_id
        if mask.sum() < 8:
            continue
        if class_id == 2:
            roughness, f0, contrast = 0.78, 0.035, fit["rubber_contrast"]
            diffuse_weight, specular_weight = 0.92, 0.14
        elif class_id == 3:
            roughness, f0, contrast = 0.48, 0.08, 0.92
            diffuse_weight, specular_weight = 0.76, 0.30
        else:
            roughness, f0, contrast = 0.24, 0.62, fit["metal_contrast"]
            diffuse_weight, specular_weight = 0.22, 0.92
        # Schlick Fresnel and a bounded GGX-like lobe.  Since the source has no
        # world normal buffer, ndotv constrains view response while broad local
        # incident colour supplies the reflection environment.
        fresnel = f0 + (1.0 - f0) * (1.0 - ndotv) ** 5
        alpha = roughness * roughness
        distribution = alpha / np.maximum(np.pi * ((ndotv * ndotv) * (alpha - 1.0) + 1.0) ** 2, 1e-3)
        distribution = np.clip(distribution, 0.0, 2.2)
        rebuilt_luma = np.exp(incident_log + detail * contrast)
        diffuse = rgb * (rebuilt_luma / luminance)[..., None]
        reflected = incident_rgb * (fresnel * distribution)[..., None]
        target = np.clip(diffuse * diffuse_weight + reflected * specular_weight, 0.0, 1.0)
        # Interior feathering avoids painting over the rendered silhouette.
        interior = cv.erode(mask.astype(np.uint8), np.ones((3, 3), np.uint8))
        alpha_mask = cv.GaussianBlur(interior.astype(np.float32), (0, 0), 0.72) * strength
        alpha_mask = np.minimum(alpha_mask, mask.astype(np.float32))[..., None]
        result = result * (1.0 - alpha_mask) + target * alpha_mask
    converted = linear_to_srgb(result)[..., ::-1]
    # Preserve source bytes outside the explicitly rendered part before video
    # encoding.  This makes the scope guarantee stronger than a decoded codec
    # comparison, whose inter-frame prediction can change unrelated blocks.
    crop = frame_bgr.copy()
    crop[active] = converted[active]
    delta = cv.absdiff(frame_bgr, crop).astype(np.float32)
    edge = cv.morphologyEx(active.astype(np.uint8), cv.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
    out = full_frame.copy()
    out[y0:y1, x0:x1] = crop
    outside_preencode_max = int(cv.absdiff(full_frame, out)[~full_active].max(initial=0))
    assert outside_preencode_max == 0
    return out, {
        "pixels": int(active.sum()),
        "mean_change": float(delta[active].mean()),
        "boundary_change": float(delta[edge].mean()) if edge.any() else 0.0,
        "outside_preencode_max": outside_preencode_max,
    }


def encode(source: Path, guide: Path, output: Path, strength: float) -> dict:
    started = time.time()
    output.parent.mkdir(parents=True, exist_ok=True)
    fit = reference_fit()
    video = cv.VideoCapture(str(source))
    assert int(video.get(cv.CAP_PROP_FRAME_COUNT)) == 480
    assert abs(video.get(cv.CAP_PROP_FPS) - 120) < 0.01
    writer = sp.Popen([
        "ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", "1344x624", "-r", "120", "-i", "-", "-threads", "3", "-c:v", "libx264",
        "-crf", "9", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ], stdin=sp.PIPE)
    rows = []
    with Guides(guide) as guides:
        for index in range(480):
            ok, frame = video.read()
            assert ok
            material, angle = guides.frame(index)
            result, metrics = relight(frame, material, angle, fit, strength)
            metrics["frame"] = index
            rows.append(metrics)
            assert writer.stdin is not None
            writer.stdin.write(result.tobytes())
    video.release()
    assert writer.stdin is not None
    writer.stdin.close()
    assert writer.wait() == 0
    return {
        "source": str(source), "source_sha256": file_sha256(source), "guide": str(guide),
        "guide_sha256": file_sha256(guide) if guide.is_file() else None, "output_sha256": file_sha256(output),
        "strength": strength, "fit": fit, "execution_seconds": time.time() - started, "frames": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("guide", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--strength", type=float, default=0.68)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    assert 0.0 <= args.strength <= 1.0
    report = encode(args.source, args.guide, args.output, args.strength)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Fit a compact, part-bound dynamic Gaussian appearance memory.

Geometry and visibility come from the existing Rebar F solution.  Appearance is
fit only on development ticks.  Every fifth tick is withheld and used solely
for the reported image error.  This is a deliberately small 4DGS experiment,
not a scene-wide radiance-field reconstruction.
"""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess as sp
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
REBAR = ROOT / "research/2026-12-23-rebar"
SPINDLE = ROOT / "research/2026-12-23-spindle/free/evidence"
OLD = ROOT / "research/2026-12-23-forge/splats"
WIDTH, HEIGHT = 1344, 624
sys.path[:0] = [str(REBAR / "programs"), str(OLD)]
import body  # noqa: E402
import lens  # noqa: E402
from run import _select_gaussians, _visible  # noqa: E402


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def encoder(path: Path, fps: int = 24) -> sp.Popen:
    return sp.Popen([
        "ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "2",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}",
        "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-crf", "16",
        "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(path),
    ], stdin=sp.PIPE)


def project(vehicle: body.Body, states, selected: np.ndarray, tick: int):
    mesh = body.deform_tick(vehicle, states, tick, damage=True, coupled=True)
    pixels, depth = lens.project(mesh["position"][selected], tick)
    pixels = np.rint(pixels).astype(np.int32)
    segment = cv.imread(str(ROOT / ".runtime/rebar/support" / f"support-{tick // 5:03d}.png"), cv.IMREAD_UNCHANGED)
    if segment is None:
        raise FileNotFoundError(f"missing support buffer {tick // 5}")
    return pixels, depth, _visible(pixels, depth, segment)


def sample(frame: np.ndarray, pixels: np.ndarray, visible: np.ndarray) -> np.ndarray:
    result = np.full((len(pixels), 3), np.nan, np.float32)
    for index in np.flatnonzero(visible):
        x, y = pixels[index]
        patch = frame[y - 1:y + 2, x - 1:x + 2]
        result[index] = np.median(patch.reshape(-1, 3), axis=0)
    return result


def basis(pixels: np.ndarray, depth: np.ndarray) -> np.ndarray:
    """A small view proxy, fixed before fitting and shared by every primitive."""
    x = pixels[:, 0] / WIDTH - .5
    y = pixels[:, 1] / HEIGHT - .5
    inv = np.clip(1.0 / np.maximum(depth, .4), 0, .25)
    return np.stack((np.ones_like(x), x, y, inv), axis=1).astype(np.float32)


def fit(samples: np.ndarray, features: np.ndarray, train: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    count = samples.shape[1]
    weights = np.zeros((count, 4, 3), np.float32)
    confidence = np.zeros(count, np.float32)
    ridge = np.eye(4, dtype=np.float32) * .08
    ridge[0, 0] = .005
    for index in range(count):
        valid = train & np.isfinite(samples[:, index, 0])
        confidence[index] = min(1.0, valid.sum() / 54.0)
        if valid.sum() < 5:
            fallback = np.nanmedian(samples[:, index], axis=0)
            weights[index, 0] = np.nan_to_num(fallback, nan=58.0)
            continue
        x, y = features[valid, index], samples[valid, index]
        weights[index] = np.linalg.solve(x.T @ x + ridge, x.T @ y)
    return weights, confidence


def predict(weights: np.ndarray, features: np.ndarray) -> np.ndarray:
    return np.clip(np.einsum("tni,nic->tnc", features, weights), 0, 255)


def draw(frame: np.ndarray, pixels: np.ndarray, visible: np.ndarray,
         colours: np.ndarray, certainty: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    layer = np.zeros_like(frame, np.float32)
    alpha = np.zeros(frame.shape[:2], np.float32)
    order = np.flatnonzero(visible)
    for index in order:
        x, y = map(int, pixels[index])
        a = .22 + .45 * float(certainty[index])
        cv.circle(alpha, (x, y), 3, a, -1, cv.LINE_AA)
        cv.circle(layer, (x, y), 3, tuple(map(float, colours[index])), -1, cv.LINE_AA)
    alpha = cv.GaussianBlur(alpha, (5, 5), .75)
    colour_alpha = np.maximum(alpha[:, :, None], 1e-4)
    # The sparse colour layer has already been antialiased by OpenCV.  Normalize
    # only where a splat exists, then composite over the photographic plate.
    mask = layer.sum(2) > 0
    out = frame.astype(np.float32)
    out[mask] = out[mask] * (1 - alpha[mask, None]) + layer[mask] * alpha[mask, None]
    return np.clip(out, 0, 255).astype(np.uint8), alpha


def zoom(image: np.ndarray, pixels: np.ndarray, visible: np.ndarray,
         target: tuple[int, int] = (640, 236)) -> np.ndarray:
    """Crop around visible remembered parts and preserve the requested aspect."""
    points = pixels[visible]
    if len(points) < 3:
        x0, y0, x1, y1 = 580, 70, 1180, 440
    else:
        x0, y0 = points.min(0) - (45, 40)
        x1, y1 = points.max(0) + (45, 40)
    x0, x1 = np.clip((x0, x1), 0, WIDTH - 1)
    y0, y1 = np.clip((y0, y1), 0, HEIGHT - 1)
    aspect = target[0] / target[1]
    width, height = max(2, x1 - x0), max(2, y1 - y0)
    if width / height < aspect:
        extra = height * aspect - width
        x0 -= extra / 2
        x1 += extra / 2
    else:
        extra = width / aspect - height
        y0 -= extra / 2
        y1 += extra / 2
    x0, x1 = max(0, int(x0)), min(WIDTH, int(np.ceil(x1)))
    y0, y1 = max(0, int(y0)), min(HEIGHT, int(np.ceil(y1)))
    crop = image[y0:y1, x0:x1]
    return cv.resize(crop, target, interpolation=cv.INTER_AREA)


def panel(memory: np.ndarray, ablation: np.ndarray, pixels: np.ndarray,
          visible: np.ndarray, tick: int) -> np.ndarray:
    canvas = np.full((HEIGHT, WIDTH, 3), (13, 20, 25), np.uint8)
    top_size = (560, 260)
    for column, (image, heading, colour) in enumerate((
        (memory, "PERSISTENT 4D PART MEMORY", (190, 233, 216)),
        (ablation, "NO-MEMORY REAPPEARANCE ABLATION", (153, 181, 255)),
    )):
        offset = column * (WIDTH // 2)
        full = cv.resize(image, top_size, interpolation=cv.INTER_AREA)
        canvas[44:304, offset + 56:offset + 616] = full
        local = zoom(image, pixels, visible)
        canvas[376:612, offset + 16:offset + 656] = local
        cv.putText(canvas, heading, (offset + 18, 27), cv.FONT_HERSHEY_DUPLEX,
                   .55, colour, 1, cv.LINE_AA)
        cv.putText(canvas, "FULL FRAME - ASPECT PRESERVED", (offset + 56, 326),
                   cv.FONT_HERSHEY_SIMPLEX, .43, (183, 196, 202), 1, cv.LINE_AA)
        cv.putText(canvas, f"DOOR / ROOF MEMORY CROP   T{tick:03d}", (offset + 16, 358),
                   cv.FONT_HERSHEY_SIMPLEX, .45, colour, 1, cv.LINE_AA)
    return canvas


def main() -> None:
    out = HERE / "outputs"
    evidence = HERE / "evidence"
    out.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    vehicle = body.load_body()
    states = body.read_states(SPINDLE / "states.csv")
    door, roof = _select_gaussians(vehicle)
    selected = np.concatenate((door, roof))
    kind = np.concatenate((np.zeros(len(door), np.uint8), np.ones(len(roof), np.uint8)))

    source = cv.VideoCapture(str(REBAR / "outputs/support-120.mp4"))
    assert source.isOpened() and int(source.get(cv.CAP_PROP_FRAME_COUNT)) == 480
    frames, pixels, depths, visible, observations, features = [], [], [], [], [], []
    for tick in range(480):
        ok, frame = source.read()
        assert ok, tick
        px, z, show = project(vehicle, states, selected, tick)
        frames.append(frame)
        pixels.append(px)
        depths.append(z)
        visible.append(show)
        observations.append(sample(frame, px, show))
        features.append(basis(px, z))
    source.release()
    observations = np.asarray(observations)
    features = np.asarray(features)
    ticks = np.arange(480)
    holdout = ticks % 5 == 4
    weights, certainty = fit(observations, features, ~holdout)
    learned = predict(weights, features)
    constant = np.broadcast_to(weights[:, 0], learned.shape)

    rows = []
    for name, estimate in (("view_model", learned), ("constant_colour", constant)):
        error = np.abs(estimate - observations)
        valid = holdout[:, None] & np.isfinite(observations[:, :, 0])
        rows.append({
            "model": name,
            "holdout_ticks": int(holdout.sum()),
            "visible_samples": int(valid.sum()),
            "mae_bgr": float(error[valid].mean()),
            "p90_bgr": float(np.percentile(error[valid], 90)),
        })

    # A no-memory ablation changes primitive identity after every visibility gap.
    # It keeps the same geometric positions but reassigns colours within each part.
    rng = np.random.default_rng(4017)
    ablation = learned.copy()
    prior = np.zeros(len(selected), bool)
    reappearance_events = 0
    reappearance_colour_error = []
    for tick in range(480):
        current = visible[tick]
        reappeared = current & ~prior
        for part in (0, 1):
            members = np.flatnonzero(reappeared & (kind == part))
            pool = np.flatnonzero(kind == part)
            if len(members):
                ablation[tick, members] = learned[tick, rng.choice(pool, len(members), replace=True)]
                reappearance_events += len(members)
                reappearance_colour_error.extend(
                    np.abs(ablation[tick, members] - learned[tick, members]).mean(1).tolist()
                )
        prior = current

    memory_video = encoder(out / "memory-120.mp4", 120)
    ablation_video = encoder(out / "ablation-120.mp4", 120)
    compare_video = encoder(out / "compare-120.mp4", 120)
    confidence_frames = np.zeros((96, HEIGHT, WIDTH), np.uint8)
    for tick in range(480):
        mem, alpha = draw(frames[tick], pixels[tick], visible[tick], learned[tick], certainty)
        abl, _ = draw(frames[tick], pixels[tick], visible[tick], ablation[tick], certainty)
        if tick % 5 == 0:
            confidence_frames[tick // 5] = np.clip(alpha * 255, 0, 255).astype(np.uint8)
        comparison = panel(mem, abl, pixels[tick], visible[tick], tick)
        memory_video.stdin.write(mem.tobytes())
        ablation_video.stdin.write(abl.tobytes())
        compare_video.stdin.write(comparison.tobytes())
    for process in (memory_video, ablation_video, compare_video):
        process.stdin.close()
        assert process.wait() == 0

    for stem in ("memory", "ablation", "compare"):
        source_name = out / f"{stem}-120.mp4"
        for target_name, graph, rate in (
            (out / f"{stem}.mp4", "select='not(mod(n,5))',setpts=N/(24*TB)", "24"),
            (out / f"{stem}-slow.mp4", "setpts=N/(30*TB)", "30"),
        ):
            sp.run(["ffmpeg", "-v", "error", "-y", "-i", str(source_name),
                    "-vf", graph, "-r", rate, "-an", "-c:v", "libx264", "-crf", "16",
                    "-preset", "veryfast", "-pix_fmt", "yuv420p", str(target_name)], check=True)

    np.savez_compressed(evidence / "memory.npz", confidence=confidence_frames)
    np.savez_compressed(evidence / "appearance.npz", vertex_index=selected, part_kind=kind,
                        weights=weights, confidence=certainty)
    summary = {
        "question": "Can part-bound learned appearance retain identity through motion and occlusion?",
        "passed_joint_visual_acceptance": False,
        "states": 480,
        "gaussians": int(len(selected)),
        "door_gaussians": int(len(door)),
        "roof_gaussians": int(len(roof)),
        "train_ticks": int((~holdout).sum()),
        "holdout_ticks": int(holdout.sum()),
        "measurements": rows,
        "ablation": {
            "reappearance_events": int(reappearance_events),
            "mean_identity_colour_jump_bgr": float(np.mean(reappearance_colour_error)),
            "p90_identity_colour_jump_bgr": float(np.percentile(reappearance_colour_error, 90)),
        },
        "memory_shape": list(confidence_frames.shape),
        "memory_dtype": str(confidence_frames.dtype),
        "input_video": str((REBAR / "outputs/support-120.mp4").relative_to(ROOT)),
        "input_sha256": sha(REBAR / "outputs/support-120.mp4"),
        "states_sha256": sha(SPINDLE / "states.csv"),
        "limitations": [
            "Sparse learned appearance is composited over the existing plate.",
            "Only door and roof parts are represented.",
            "The main camera offers few strong door reappearance events.",
            "This is not a scene-wide learned 4D radiance field.",
        ],
    }
    (evidence / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    with (evidence / "holdout.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()

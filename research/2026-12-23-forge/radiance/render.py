#!/usr/bin/env python3
"""Render learned Gaussian appearance on bound and rigid-control trajectories."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
REBAR = ROOT / "research/2026-12-23-rebar"
PROGRAMS = REBAR / "programs"
SPINDLE = ROOT / "research/2026-12-23-spindle/free/evidence"
WIDTH, HEIGHT = 1344, 624
sys.path.insert(0, str(PROGRAMS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import body  # noqa: E402
import lens  # noqa: E402
from prepare import visible  # noqa: E402


def encoder(path: Path, fps: int) -> subprocess.Popen:
    return subprocess.Popen(
        ["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo",
         "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(fps), "-i", "-",
         "-an", "-c:v", "libx264", "-crf", "16", "-preset", "veryfast",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE,
    )


def radiance(model, ids: np.ndarray, view: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    logits = model["base"][ids] + np.einsum("bij,bj->bi", model["linear"][ids], view)
    return 1 / (1 + np.exp(-logits)), model["opacity"][ids, 0]


def splat(frame: np.ndarray, pixels: np.ndarray, show: np.ndarray,
          colour: np.ndarray, opacity: np.ndarray) -> np.ndarray:
    accum = np.zeros((HEIGHT, WIDTH, 3), np.float32)
    weight = np.zeros((HEIGHT, WIDTH), np.float32)
    kernel = cv.getGaussianKernel(7, 1.20)
    kernel = kernel @ kernel.T
    kernel /= kernel.max()
    for i in np.flatnonzero(show):
        x, y = np.rint(pixels[i]).astype(int)
        w = kernel * float(opacity[i]) * .72
        accum[y-3:y+4, x-3:x+4] += w[:, :, None] * colour[i]
        weight[y-3:y+4, x-3:x+4] += w
    alpha = np.clip(weight, 0, .88)
    rgb = frame[:, :, ::-1].astype(np.float32) / 255
    learned = accum / np.maximum(weight[:, :, None], 1e-6)
    rgb = rgb * (1 - alpha[:, :, None]) + learned * alpha[:, :, None]
    return np.clip(rgb[:, :, ::-1] * 255, 0, 255).astype(np.uint8)


def label(frame: np.ndarray, title: str, tick: int, holdout: bool) -> None:
    cv.rectangle(frame, (12, 12), (490, 65), (7, 18, 25), -1)
    cv.putText(frame, title, (28, 38), cv.FONT_HERSHEY_DUPLEX, .60, (226, 235, 237), 1, cv.LINE_AA)
    cv.putText(frame, f"tick {tick:03d}  {'HELD OUT' if holdout else 'TRAIN RANGE'}",
               (28, 58), cv.FONT_HERSHEY_SIMPLEX, .45, (120, 220, 188) if holdout else (158, 181, 191), 1, cv.LINE_AA)


def run(model_path: Path, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    model = np.load(model_path)
    vertex = model["vertex_index"].astype(np.int32)
    vehicle = body.load_body()
    states = body.read_states(SPINDLE / "states.csv")
    base_mesh = body.deform_tick(vehicle, states, 0, damage=True, coupled=True)
    local_zero = base_mesh["position_local"][vertex]
    cap = cv.VideoCapture(str(REBAR / "outputs/support-120.mp4"))
    bound_stream = encoder(output / "radiance-bound-120.mp4", 120)
    compare_stream = encoder(output / "radiance-compare-120.mp4", 120)
    holdout_ranges = ((90, 119), (210, 239), (360, 389))
    visible_counts = []
    frame_metrics = []
    for tick in range(480):
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError(tick)
        mesh = body.deform_tick(vehicle, states, tick, damage=True, coupled=True)
        world_bound = mesh["position"][vertex]
        rotation = body._quaternion_matrix(states[tick])
        translation = np.array((states[tick].x, states[tick].y, states[tick].z), np.float32)
        world_rigid = local_zero @ rotation.T + translation
        bound_px, bound_depth = lens.project(world_bound, tick)
        rigid_px, rigid_depth = lens.project(world_rigid, tick)
        segment = cv.imread(str(ROOT / ".runtime/rebar/support" / f"support-{tick // 5:03d}.png"), cv.IMREAD_UNCHANGED)
        bound_show = visible(bound_px, bound_depth, segment)
        rigid_show = visible(rigid_px, rigid_depth, segment)
        _k, _camera_rotation, _translation, eye = lens.sample(tick)
        direction = eye[None] - world_bound
        direction /= np.maximum(np.linalg.norm(direction, axis=1, keepdims=True), 1e-8)
        direction = direction @ rotation
        ids = np.arange(len(vertex))
        colour, opacity = radiance(model, ids, direction)
        bound = splat(frame, bound_px, bound_show, colour, opacity)
        rigid = splat(frame, rigid_px, rigid_show, colour, opacity)
        held = any(begin <= tick <= end for begin, end in holdout_ranges)
        clean = bound.copy()
        label(bound, "LEARNED BOUND RADIANCE", tick, held)
        label(rigid, "RIGID-ONLY CONTROL", tick, held)
        panel = np.full_like(frame, 18)
        panel[:, :WIDTH//2] = cv.resize(bound, (WIDTH//2, HEIGHT))
        panel[:, WIDTH//2:] = cv.resize(rigid, (WIDTH//2, HEIGHT))
        cv.line(panel, (WIDTH//2, 0), (WIDTH//2, HEIGHT), (95, 119, 130), 2)
        bound_stream.stdin.write(clean.tobytes())
        compare_stream.stdin.write(panel.tobytes())
        visible_counts.append((tick, int(bound_show.sum()), int(rigid_show.sum()), held))
        changed = np.any(bound != frame, axis=2) | np.any(rigid != frame, axis=2)
        frame_metrics.append({
            "tick": tick, "heldout": held, "changed_pixels": int(changed.sum()),
            "appearance_mae": float(np.abs(bound.astype(np.float32) - frame).mean()),
            "bound_rigid_roi_mae": float(np.abs(bound.astype(np.float32) - rigid)[changed].mean()) if changed.any() else 0.0,
        })
    cap.release()
    for stream in (bound_stream, compare_stream):
        stream.stdin.close()
        if stream.wait() != 0:
            raise RuntimeError("encoder failed")
    for stem in ("radiance-bound", "radiance-compare"):
        source = output / f"{stem}-120.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-vf",
                        "select='not(mod(n,5))',setpts=N/(24*TB)", "-r", "24", "-an",
                        "-c:v", "libx264", "-crf", "16", "-preset", "veryfast",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output / f"{stem}.mp4")], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-vf",
                        "setpts=4*PTS", "-r", "30", "-an", "-c:v", "libx264", "-crf", "16",
                        "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                        str(output / f"{stem}-slow.mp4")], check=True)
    held_rows = [row for row in frame_metrics if row["heldout"]]
    train_rows = [row for row in frame_metrics if not row["heldout"]]
    (output / "visibility.json").write_text(json.dumps({
        "ticks": len(visible_counts),
        "heldout_ticks": sum(row[3] for row in visible_counts),
        "bound_visible_min_max": [min(row[1] for row in visible_counts), max(row[1] for row in visible_counts)],
        "rigid_visible_min_max": [min(row[2] for row in visible_counts), max(row[2] for row in visible_counts)],
        "train_bound_rigid_roi_mae": float(np.mean([row["bound_rigid_roi_mae"] for row in train_rows])),
        "holdout_bound_rigid_roi_mae": float(np.mean([row["bound_rigid_roi_mae"] for row in held_rows])),
        "holdout_appearance_mae_full_frame": float(np.mean([row["appearance_mae"] for row in held_rows])),
        "note": "MAE is 8-bit RGB. Held-out windows belong to the same scene and camera.",
    }, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.model, args.output)

#!/usr/bin/env python3
"""Prepare visible Rebar F surface observations for radiance fitting."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
REBAR = ROOT / "research/2026-12-23-rebar"
PROGRAMS = REBAR / "programs"
SPINDLE = ROOT / "research/2026-12-23-spindle/free/evidence"
SPLATS = ROOT / "research/2026-12-23-forge/splats/outputs/gaussians.npz"
WIDTH, HEIGHT = 1344, 624
sys.path.insert(0, str(PROGRAMS))
import body  # noqa: E402
import lens  # noqa: E402


def visible(pixels: np.ndarray, depth: np.ndarray, segmentation: np.ndarray) -> np.ndarray:
    xy = np.rint(pixels).astype(np.int32)
    x, y = xy.T
    inside = (depth > .1) & (x >= 5) & (x < WIDTH - 5) & (y >= 5) & (y < HEIGHT - 5)
    result = np.zeros(len(x), bool)
    ids = np.flatnonzero(inside)
    xx, yy = x[ids], y[ids]
    scene_depth = segmentation[yy, xx, 2].astype(np.float32) * (65 / 255)
    result[ids] = (segmentation[yy, xx, 3] == 0) | (depth[ids] <= scene_depth + .20)
    return result


def run(output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    vehicle = body.load_body()
    states = body.read_states(SPINDLE / "states.csv")
    source = np.load(SPLATS)
    vertex = source["vertex_index"].astype(np.int32)
    kind = source["part_kind"].astype(np.uint8)
    cap = cv.VideoCapture(str(REBAR / "outputs/support-120.mp4"))
    rows = {key: [] for key in ("gaussian", "tick", "target", "background", "view", "train", "kind")}
    holdout_ranges = ((90, 119), (210, 239), (360, 389))
    for tick in range(480):
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError(tick)
        mesh = body.deform_tick(vehicle, states, tick, damage=True, coupled=True)
        world = mesh["position"][vertex]
        pixels, depth = lens.project(world, tick)
        segment = cv.imread(str(ROOT / ".runtime/rebar/support" / f"support-{tick // 5:03d}.png"), cv.IMREAD_UNCHANGED)
        use = visible(pixels, depth, segment)
        ids = np.flatnonzero(use)
        if not len(ids):
            continue
        xy = np.rint(pixels[ids]).astype(np.int32)
        target = frame[xy[:, 1], xy[:, 0], ::-1].astype(np.float32) / 255
        background = []
        for x, y in xy:
            patch = frame[y-4:y+5, x-4:x+5, ::-1].reshape(-1, 3)
            ring = np.concatenate((patch[:18], patch[-18:]), axis=0)
            background.append(np.median(ring, axis=0) / 255)
        _k, rotation, _translation, eye = lens.sample(tick)
        direction_world = eye[None] - world[ids]
        direction_world /= np.maximum(np.linalg.norm(direction_world, axis=1, keepdims=True), 1e-8)
        vehicle_rotation = body._quaternion_matrix(states[tick])
        direction_local = direction_world @ vehicle_rotation
        is_holdout = any(begin <= tick <= end for begin, end in holdout_ranges)
        rows["gaussian"].append(ids.astype(np.int32))
        rows["tick"].append(np.full(len(ids), tick, np.int16))
        rows["target"].append(target.astype(np.float16))
        rows["background"].append(np.asarray(background, np.float16))
        rows["view"].append(direction_local.astype(np.float16))
        rows["train"].append(np.full(len(ids), not is_holdout, bool))
        rows["kind"].append(kind[ids])
    cap.release()
    packed = {key: np.concatenate(value) for key, value in rows.items()}
    packed["vertex_index"] = vertex
    packed["gaussian_kind"] = kind
    np.savez_compressed(output, **packed)
    summary = {
        "observations": int(len(packed["tick"])),
        "train_observations": int(packed["train"].sum()),
        "holdout_observations": int((~packed["train"]).sum()),
        "holdout_ticks": [list(item) for item in holdout_ranges],
        "split": "three contiguous 30-tick windows; same scene and camera, not cross-scene evidence",
    }
    output.with_suffix(".json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)

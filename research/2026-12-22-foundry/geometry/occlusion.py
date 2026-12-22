#!/usr/bin/env python3
"""Estimate landmark and structural-edge visibility from the actual car mesh.

The calculation uses a 24 Hz depth buffer reconstructed from all solid shell
vertices at the same 120 Hz physical instants as ``target.npz``.  It does not
read the semantic object-ID pass.  Wheel landmarks use the exposed outer band
of each tyre mesh, so a hidden hub centre cannot make a wheel count as visible.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import cv2 as cv
import numpy as np

from build import BEARING, HERE, HIT, H, KEELSON, ROOT, RUNTIME, TICKS, W, project

cv.setNumThreads(1)
DEPTH_TOLERANCE_M = 0.085
EDGE_SAMPLES = 9


def lookup(depth_image: np.ndarray, uv: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    xy = np.rint(uv).astype(np.int32)
    inside = ((xy[:, 0] >= 0) & (xy[:, 0] < W) & (xy[:, 1] >= 0) & (xy[:, 1] < H))
    result = np.full(len(xy), np.inf, dtype="f4")
    result[inside] = depth_image[xy[inside, 1], xy[inside, 0]]
    return result, inside


def visibility_score(sample_depth: np.ndarray, buffer_depth: np.ndarray, inside: np.ndarray) -> np.ndarray:
    delta = np.maximum(sample_depth - buffer_depth, 0.0)
    score = np.exp(-delta / DEPTH_TOLERANCE_M).astype("f4")
    score[~inside | ~np.isfinite(buffer_depth)] = 0.0
    return score


def main() -> None:
    sys.path.insert(0, str(BEARING / "dynamics"))
    import solve  # type: ignore

    target = np.load(HERE / "target.npz", allow_pickle=False)
    hold = np.load(KEELSON / "physics/hold-input.npz", allow_pickle=False)
    surface = np.load(RUNTIME / "buckle-feedback.npz", allow_pickle=False)["offset"]
    structure = np.load(RUNTIME / "structure-feedback.npz", allow_pickle=False)["state"]
    camera = np.load(ROOT / ".runtime/rivet/camera.npz", allow_pickle=False)
    support = target["support_z"]
    hold_tick = int(hold["hold_tick"])

    shell = solve.Shell()
    world = solve.base_world()
    start = solve.HIT
    for key in ("crush", "damage"):
        world[key][start + hold_tick + 1:start + 480] = world[key][start + hold_tick]
    rest = shell.vertices[:, :3]
    material = shell.vertices[:, 8].astype(np.int16)
    solid_ids = np.flatnonzero(shell.solid)
    wheel_groups: list[np.ndarray] = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            wheel_groups.append(np.flatnonzero(
                (material == 4) & (np.sign(rest[:, 0]) == sx) & (np.sign(rest[:, 1]) == sy)
            ))

    score = np.zeros((96, 29), dtype="f4")
    wheel_radius_px = np.zeros((96, 4), dtype="f4")
    wheel_edge_visible_fraction = np.zeros((96, 4), dtype="f4")
    edge_score = np.zeros((96, len(target["edge"])), dtype="f4")
    depth_coverage = np.zeros(96, dtype="f4")
    try:
        for frame, tick in enumerate(TICKS):
            source_tick = min(int(tick), hold_tick)
            field = surface[source_tick] if tick <= hold_tick else hold["frozen_surface"].astype("f4")
            state = structure[source_tick] if tick <= hold_tick else hold["frozen_structure"].astype("f4")
            panel = shell.evaluate(int(tick), field, state, world)
            points = panel @ hold["rotation"][tick].T + hold["position_m"][tick]
            points[:, 2] += support[frame]
            eye, aim, lens = (camera[k][HIT + tick] for k in ("eye", "aim", "lens"))

            full_uv, full_depth = project(points[solid_ids], eye, aim, lens)
            pixel = np.rint(full_uv).astype(np.int32)
            inside = (
                (full_depth > 0) & (pixel[:, 0] >= 0) & (pixel[:, 0] < W)
                & (pixel[:, 1] >= 0) & (pixel[:, 1] < H)
            )
            zbuffer = np.full(H * W, np.inf, dtype="f4")
            flat = pixel[inside, 1] * W + pixel[inside, 0]
            np.minimum.at(zbuffer, flat, full_depth[inside])
            zbuffer = zbuffer.reshape(H, W)
            # Close sub-pixel holes from vertex-only rasterisation without
            # moving the visible surface farther from the camera.
            zbuffer = cv.erode(zbuffer, np.ones((3, 3), np.uint8))
            depth_coverage[frame] = float(np.isfinite(zbuffer).mean())

            sample_buffer, sample_inside = lookup(zbuffer, target["uv"][frame])
            score[frame] = visibility_score(target["depth"][frame], sample_buffer, sample_inside)

            # Override the four wheel scores with the visible fraction of the
            # outer 30 percent of their projected tyre mesh.
            for wheel, group in enumerate(wheel_groups):
                group_uv, group_depth = project(points[group], eye, aim, lens)
                centre = target["uv"][frame, wheel]
                radius = np.linalg.norm(group_uv - centre, axis=1)
                wheel_radius_px[frame, wheel] = float(np.quantile(radius, 0.90))
                rim = radius >= np.quantile(radius, 0.70)
                buffer, in_view = lookup(zbuffer, group_uv[rim])
                samples = visibility_score(group_depth[rim], buffer, in_view)
                raw_fraction = float((samples >= 0.45).mean())
                wheel_edge_visible_fraction[frame, wheel] = raw_fraction
                # Roughly half a closed tyre surface is back-facing even when
                # the wheel is fully exposed.  Normalise the raw surface
                # fraction to a useful 0..1 landmark score while preserving
                # the unnormalised evidence in its own array.
                score[frame, wheel] = min(1.0, raw_fraction / 0.35)

            for number, (a, b) in enumerate(target["edge"]):
                alpha = np.linspace(0.0, 1.0, EDGE_SAMPLES, dtype="f4")[:, None]
                segment_uv = target["uv"][frame, a] * (1 - alpha) + target["uv"][frame, b] * alpha
                segment_depth = target["depth"][frame, a] * (1 - alpha[:, 0]) + target["depth"][frame, b] * alpha[:, 0]
                buffer, in_view = lookup(zbuffer, segment_uv)
                edge_score[frame, number] = visibility_score(segment_depth, buffer, in_view).mean()
    finally:
        shell.context.release()

    visibility = (score >= 0.45).astype(np.uint8)
    edge_visibility = (edge_score >= 0.45).astype(np.uint8)
    np.savez_compressed(
        HERE / "occlusion.npz",
        score=score,
        visibility=visibility,
        edge_score=edge_score,
        edge_visibility=edge_visibility,
        wheel_radius_px=wheel_radius_px,
        wheel_edge_visible_fraction=wheel_edge_visible_fraction,
        depth_coverage=depth_coverage,
        depth_tolerance_m=np.asarray(DEPTH_TOLERANCE_M, dtype="f4"),
    )
    report = {
        "schema": "foundry-mesh-occlusion-v1",
        "frames": 96,
        "landmarks": 29,
        "edges": int(len(target["edge"])),
        "mean_visible_landmark_fraction": round(float(visibility.mean()), 6),
        "mean_visible_edge_fraction": round(float(edge_visibility.mean()), 6),
        "mean_wheel_edge_visible_fraction": round(float(wheel_edge_visible_fraction.mean()), 6),
        "depth_buffer_coverage_range": [round(float(depth_coverage.min()), 6), round(float(depth_coverage.max()), 6)],
        "method": "all solid mesh vertices, 3x3 minimum-depth closure, 85 mm depth tolerance; wheel score normalised by 0.35",
        "limits": [
            "The depth buffer rasterises dense vertices rather than triangles; 3x3 minimum-depth closure covers sub-pixel holes.",
            "Wheel scores measure the visible outer 30 percent of projected tyre vertices, not the hidden wheel centre.",
            "The 85 mm tolerance accommodates vertex spacing and reduced-order shell offsets; it is not a physical clearance.",
        ],
    }
    (HERE / "occlusion.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

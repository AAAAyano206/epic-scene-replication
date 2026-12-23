#!/usr/bin/env python3
"""Bind diagnostic Gaussian primitives to Rebar's deforming vehicle surface.

This is a deliberately small 4DGS interface experiment.  It uses the real
Rebar F part IDs, 480 physical states and camera, then compares two surface
representations:

* ``bound`` follows the door and roof vertices after physical deformation;
* ``rigid`` keeps the tick-zero local surface and applies only rigid motion.

The program does not train a radiance field.  Its purpose is to prove the
part/local-coordinate data contract, visibility test and old-damage freeze
before appearance learning is allowed to change the image.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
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
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "outputs"
WIDTH, HEIGHT = 1344, 624

sys.path.insert(0, str(PROGRAMS))
import body  # noqa: E402
import lens  # noqa: E402


def _encoder(path: Path, fps: int) -> subprocess.Popen:
    return subprocess.Popen(
        [
            "ffmpeg", "-v", "error", "-nostdin", "-y", "-threads", "2",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}",
            "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-crf", "16",
            "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(path),
        ],
        stdin=subprocess.PIPE,
    )


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _select_gaussians(vehicle: body.Body) -> tuple[np.ndarray, np.ndarray]:
    names = vehicle.part_names
    door_ids = [names.index("door_FL_body"), names.index("door_RL_body")]
    door = np.isin(vehicle.part, door_ids) & body.old_damage_mask(vehicle)
    # The roof is part of the single body mesh. Select only its upper central
    # surface so bumpers, doors and underbody cannot enter this diagnostic set.
    x, y, z = vehicle.position.T
    roof = (vehicle.part == names.index("body")) & (np.abs(x) < .78)
    roof &= (y > -1.24) & (y < 1.20) & (z > .43)
    rng = np.random.default_rng(4204)

    def choose(mask: np.ndarray, count: int) -> np.ndarray:
        candidates = np.flatnonzero(mask)
        if len(candidates) <= count:
            return candidates
        return np.sort(rng.choice(candidates, count, replace=False))

    return choose(door, 420), choose(roof, 420)


def _project(points: np.ndarray, tick: int) -> tuple[np.ndarray, np.ndarray]:
    pixels, depth = lens.project(points, tick)
    return np.rint(pixels).astype(np.int32), depth


def _visible(pixels: np.ndarray, depth: np.ndarray, segmentation: np.ndarray) -> np.ndarray:
    x, y = pixels.T
    inside = (depth > .1) & (x >= 1) & (x < WIDTH - 1) & (y >= 1) & (y < HEIGHT - 1)
    result = np.zeros(len(pixels), dtype=bool)
    selected = np.flatnonzero(inside)
    if not len(selected):
        return result
    xx, yy = x[selected], y[selected]
    opaque = segmentation[yy, xx, 3] > 0
    scene_depth = segmentation[yy, xx, 2].astype(np.float32) * (65.0 / 255.0)
    # Keep the nearest vehicle surface and reject points hidden by the vault,
    # vehicle itself or foreground geometry. Segmentation has 8-bit depth.
    result[selected] = (~opaque) | (depth[selected] <= scene_depth + .20)
    return result


def _draw_splats(frame: np.ndarray, pixels: np.ndarray, show: np.ndarray,
                 colour: tuple[int, int, int]) -> np.ndarray:
    layer = np.zeros_like(frame, dtype=np.float32)
    alpha = np.zeros(frame.shape[:2], dtype=np.float32)
    for x, y in pixels[show]:
        cv.circle(alpha, (int(x), int(y)), 2, .90, -1, cv.LINE_AA)
    alpha = cv.GaussianBlur(alpha, (7, 7), 1.15)
    for channel, value in enumerate(colour):
        layer[:, :, channel] = value
    a = np.clip(alpha[:, :, None], 0, .78)
    return np.clip(frame * (1 - a) + layer * a, 0, 255).astype(np.uint8)


def _label(image: np.ndarray, heading: str, detail: str, colour: tuple[int, int, int]) -> None:
    cv.rectangle(image, (0, 0), (image.shape[1], 55), (10, 22, 30), -1)
    cv.putText(image, heading, (18, 25), cv.FONT_HERSHEY_DUPLEX, .62, colour, 1, cv.LINE_AA)
    cv.putText(image, detail, (18, 47), cv.FONT_HERSHEY_SIMPLEX, .47, (218, 226, 229), 1, cv.LINE_AA)


def _panel(bound: np.ndarray, rigid: np.ndarray, tick: int, gap_px: float,
           visible_door: int, visible_roof: int) -> np.ndarray:
    left = cv.resize(bound, (656, 304), interpolation=cv.INTER_AREA)
    right = cv.resize(rigid, (656, 304), interpolation=cv.INTER_AREA)
    _label(left, "BOUND SURFACE", f"door {visible_door}  roof {visible_roof}  tick {tick:03d}", (113, 229, 192))
    _label(right, "RIGID CONTROL", f"bound-control projected gap {gap_px:.2f} px", (112, 170, 255))
    canvas = np.full((HEIGHT, WIDTH, 3), (18, 27, 33), np.uint8)
    canvas[76:380, 8:664] = left
    canvas[76:380, 680:1336] = right
    cv.putText(canvas, "cyan = left-door old damage    amber = roof support surface",
               (30, 426), cv.FONT_HERSHEY_DUPLEX, .68, (225, 233, 235), 1, cv.LINE_AA)
    cv.putText(canvas, "same Rebar F state, same camera, same photographic plate",
               (30, 462), cv.FONT_HERSHEY_SIMPLEX, .64, (165, 186, 197), 1, cv.LINE_AA)
    cv.putText(canvas, "4D part binding diagnostic - appearance learning disabled",
               (30, 503), cv.FONT_HERSHEY_SIMPLEX, .64, (165, 186, 197), 1, cv.LINE_AA)
    cv.putText(canvas, "A valid binding must freeze old door damage and allow roof deformation independently.",
               (30, 548), cv.FONT_HERSHEY_SIMPLEX, .60, (113, 229, 192), 1, cv.LINE_AA)
    return canvas


def run(output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    vehicle = body.load_body()
    states = body.read_states(SPINDLE / "states.csv")
    door_index, roof_index = _select_gaussians(vehicle)
    selected = np.concatenate((door_index, roof_index))
    kind = np.concatenate((np.zeros(len(door_index), np.uint8), np.ones(len(roof_index), np.uint8)))
    base = body.deform_tick(vehicle, states, 0, damage=True, coupled=True)
    local_zero = base["position_local"][selected]
    feature = np.where(kind[:, None] == 0, np.array([[1., .55, .25]]), np.array([[.25, .68, 1.]])).astype("f4")
    np.savez_compressed(
        output / "gaussians.npz", vertex_index=selected, part_kind=kind,
        local_zero=local_zero, feature_rgb=feature,
        scale_m=np.full((len(selected), 3), [.014, .014, .006], dtype="f4"),
        opacity=np.full(len(selected), .90, dtype="f4"),
    )

    source = cv.VideoCapture(str(REBAR / "outputs/support-120.mp4"))
    if not source.isOpened() or int(source.get(cv.CAP_PROP_FRAME_COUNT)) != 480:
        raise RuntimeError("expected the 480-frame Rebar support-120.mp4")
    comparison_120 = _encoder(output / "comparison-120.mp4", 120)
    bound_120 = _encoder(output / "bound-surface-120.mp4", 120)
    rows: list[dict[str, float | int]] = []
    old_reference = None
    for tick in range(480):
        ok, frame = source.read()
        if not ok:
            raise RuntimeError(f"video ended at tick {tick}")
        mesh = body.deform_tick(vehicle, states, tick, damage=True, coupled=True)
        world_bound = mesh["position"][selected]
        rotation = body._quaternion_matrix(states[tick])
        translation = np.array((states[tick].x, states[tick].y, states[tick].z), dtype="f4")
        world_rigid = local_zero @ rotation.T + translation
        bound_px, bound_z = _project(world_bound, tick)
        rigid_px, rigid_z = _project(world_rigid, tick)
        segment = cv.imread(str(ROOT / ".runtime/rebar/support" / f"support-{tick // 5:03d}.png"), cv.IMREAD_UNCHANGED)
        if segment is None:
            raise FileNotFoundError(f"missing support segmentation for tick {tick // 5}")
        visible = _visible(bound_px, bound_z, segment)
        rigid_visible = _visible(rigid_px, rigid_z, segment)
        bound = _draw_splats(frame, bound_px, visible & (kind == 0), (190, 230, 55))
        bound = _draw_splats(bound, bound_px, visible & (kind == 1), (55, 178, 255))
        rigid = _draw_splats(frame, rigid_px, rigid_visible & (kind == 0), (75, 125, 255))
        rigid = _draw_splats(rigid, rigid_px, rigid_visible & (kind == 1), (55, 178, 255))
        comparison = _panel(
            bound, rigid, tick,
            float(np.median(np.linalg.norm(bound_px - rigid_px, axis=1))),
            int(np.sum(visible & (kind == 0))), int(np.sum(visible & (kind == 1))),
        )
        comparison_120.stdin.write(comparison.tobytes())
        bound_120.stdin.write(bound.tobytes())
        door_local = mesh["position_local"][door_index]
        if tick == 84:
            old_reference = door_local.copy()
        freeze_error = float(np.max(np.abs(door_local - old_reference))) if old_reference is not None else 0.0
        rows.append({
            "tick": tick, "door_visible": int(np.sum(visible & (kind == 0))),
            "roof_visible": int(np.sum(visible & (kind == 1))),
            "door_freeze_max_m": freeze_error,
            "median_bound_rigid_px": float(np.median(np.linalg.norm(bound_px - rigid_px, axis=1))),
            "max_bound_rigid_px": float(np.max(np.linalg.norm(bound_px - rigid_px, axis=1))),
            "roof_max_m": float(max(states[tick].d0, states[tick].d1, states[tick].d2, states[tick].d3)),
        })
    source.release()
    for stream in (comparison_120, bound_120):
        stream.stdin.close()
        if stream.wait() != 0:
            raise RuntimeError("ffmpeg encoder failed")

    with (output / "metrics.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "gaussians": len(selected), "door_gaussians": len(door_index),
        "roof_gaussians": len(roof_index),
        "door_freeze_max_m_after_tick_84": max(float(row["door_freeze_max_m"]) for row in rows[84:]),
        "peak_bound_rigid_px": max(float(row["max_bound_rigid_px"]) for row in rows),
        "peak_roof_support_m": max(float(row["roof_max_m"]) for row in rows),
        "ticks_with_visible_door": sum(int(row["door_visible"]) > 0 for row in rows),
        "ticks_with_visible_roof": sum(int(row["roof_visible"]) > 0 for row in rows),
        "method": "physics-bound Gaussian proxy; no learned radiance or temporal deformation field",
        "input": {
            "states": str((SPINDLE / "states.csv").relative_to(ROOT)),
            "states_sha256": _sha256(SPINDLE / "states.csv"),
            "video": str((REBAR / "outputs/support-120.mp4").relative_to(ROOT)),
            "video_sha256": _sha256(REBAR / "outputs/support-120.mp4"),
            "vehicle": str(Path(vehicle.source).relative_to(ROOT)),
            "vehicle_sha256": vehicle.source_sha256,
        },
    }
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")

    commands = [
        ("comparison-120.mp4", "comparison.mp4", "24"),
        ("comparison-120.mp4", "comparison-slow.mp4", "30"),
        ("bound-surface-120.mp4", "bound-surface.mp4", "24"),
        ("bound-surface-120.mp4", "bound-surface-slow.mp4", "30"),
    ]
    for source_name, target_name, fps in commands:
        args = ["ffmpeg", "-v", "error", "-y", "-i", str(output / source_name)]
        if target_name in {"comparison.mp4", "bound-surface.mp4"}:
            args += ["-vf", "select='not(mod(n,5))',setpts=N/(24*TB)", "-r", "24"]
        else:
            args += ["-vf", "setpts=4*PTS", "-r", fps]
        args += ["-an", "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output / target_name)]
        subprocess.run(args, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    run(parser.parse_args().output)

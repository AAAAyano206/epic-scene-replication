#!/usr/bin/env python3
"""Composite restrained rigid-body crash debris into the three G63 source shots.

This is a deterministic, camera-space 3D rigid-body pass. It deliberately uses
few pieces. Each fragment has gravity, drag, angular velocity, ground contact,
friction, restitution, a projected contact shadow, and short exposure blur.
The wreck pass adds only low-energy settling fragments. A removal pass for the
source model's discontinuous fifth wheel was visually rejected because compact
inpainting damaged the wet-road texture more than the original defect.
"""

from __future__ import annotations

import argparse
import dataclasses
import math
import pathlib
import random
import subprocess
from typing import Iterable

import cv2
import numpy as np


FPS = 24.0
WIDTH = 1344
HEIGHT = 768
CX = WIDTH / 2.0
CY = 400.0
FOCAL = 1050.0
GROUND_Y = -2.0


@dataclasses.dataclass
class Material:
    name: str
    bgr: tuple[int, int, int]
    alpha: float
    edge_bgr: tuple[int, int, int]


MATERIALS = {
    "glass": Material("glass", (170, 181, 176), 0.23, (162, 174, 169)),
    "paint": Material("paint", (8, 9, 9), 0.84, (42, 45, 44)),
    "trim": Material("trim", (16, 18, 18), 0.88, (54, 58, 56)),
    "chrome": Material("chrome", (131, 138, 136), 0.61, (174, 181, 178)),
    "amber": Material("amber", (17, 94, 171), 0.46, (31, 136, 202)),
}


def rotation_matrix(axis: np.ndarray, angle: float) -> np.ndarray:
    axis = axis / max(float(np.linalg.norm(axis)), 1e-8)
    x, y, z = axis
    c = math.cos(angle)
    s = math.sin(angle)
    cc = 1.0 - c
    return np.array(
        [
            [c + x * x * cc, x * y * cc - z * s, x * z * cc + y * s],
            [y * x * cc + z * s, c + y * y * cc, y * z * cc - x * s],
            [z * x * cc - y * s, z * y * cc + x * s, c + z * z * cc],
        ],
        dtype=np.float64,
    )


def project(point: np.ndarray) -> tuple[float, float] | None:
    x, y, z = (float(v) for v in point)
    if z <= 0.2:
        return None
    return CX + FOCAL * x / z, CY - FOCAL * y / z


def unproject(u: float, v: float, depth: float) -> np.ndarray:
    return np.array(
        [(u - CX) * depth / FOCAL, (CY - v) * depth / FOCAL, depth],
        dtype=np.float64,
    )


@dataclasses.dataclass
class Body:
    launch_frame: int
    position: np.ndarray
    velocity: np.ndarray
    axis: np.ndarray
    angular_speed: float
    vertices: np.ndarray
    radius: float
    restitution: float
    friction: float
    drag: float
    material: Material
    life_frames: int
    angle: float = 0.0
    previous_position: np.ndarray | None = None
    bounce_count: int = 0

    def step(self, frame: int) -> None:
        if frame < self.launch_frame:
            return
        self.previous_position = self.position.copy()
        dt = 1.0 / FPS / 4.0
        for _ in range(4):
            self.velocity[1] -= 9.81 * dt
            self.velocity *= math.exp(-self.drag * dt)
            self.position += self.velocity * dt
            self.angle += self.angular_speed * dt
            bottom = self.position[1] - self.radius
            if bottom < GROUND_Y:
                self.position[1] = GROUND_Y + self.radius
                if self.velocity[1] < 0.0:
                    self.velocity[1] = -self.velocity[1] * self.restitution
                    self.velocity[0] *= self.friction
                    self.velocity[2] *= self.friction
                    self.angular_speed *= 0.78
                    self.bounce_count += 1
                if abs(self.velocity[1]) < 0.16 and self.bounce_count > 1:
                    self.velocity[1] = 0.0
                if self.velocity[1] == 0.0:
                    ground_decay = math.exp(-4.8 * dt)
                    self.velocity[0] *= ground_decay
                    self.velocity[2] *= ground_decay

    def visible(self, frame: int) -> bool:
        return self.launch_frame <= frame < self.launch_frame + self.life_frames


def fragment_vertices(rng: random.Random, size: float, kind: str) -> np.ndarray:
    if kind == "glass":
        return np.array(
            [
                [-0.62 * size, -0.26 * size, 0.0],
                [0.74 * size, -0.43 * size, 0.0],
                [0.12 * size, 0.71 * size, 0.0],
            ],
            dtype=np.float64,
        )
    skew = rng.uniform(-0.25, 0.25) * size
    return np.array(
        [
            [-0.60 * size, -0.28 * size, 0.0],
            [0.60 * size, -0.34 * size + skew, 0.0],
            [0.55 * size, 0.34 * size, 0.0],
            [-0.55 * size, 0.28 * size - skew, 0.0],
        ],
        dtype=np.float64,
    )


def make_event(
    rng: random.Random,
    frame: int,
    screen_origin: tuple[float, float],
    depth: float,
    counts: dict[str, int],
    velocity_center: tuple[float, float, float],
    velocity_spread: tuple[float, float, float],
    size_range: tuple[float, float],
    life: tuple[int, int],
) -> list[Body]:
    bodies: list[Body] = []
    origin = unproject(screen_origin[0], screen_origin[1], depth)
    for kind, count in counts.items():
        for _ in range(count):
            size = rng.uniform(*size_range)
            offset = np.array(
                [rng.uniform(-0.06, 0.06), rng.uniform(-0.035, 0.07), rng.uniform(-0.05, 0.05)]
            )
            velocity = np.array(
                [
                    rng.gauss(velocity_center[0], velocity_spread[0]),
                    max(0.15, rng.gauss(velocity_center[1], velocity_spread[1])),
                    rng.gauss(velocity_center[2], velocity_spread[2]),
                ],
                dtype=np.float64,
            )
            axis = np.array([rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)], dtype=np.float64)
            bodies.append(
                Body(
                    launch_frame=frame + rng.choice([0, 0, 0, 1, 2]),
                    position=origin + offset,
                    velocity=velocity,
                    axis=axis,
                    angular_speed=rng.uniform(7.0, 22.0),
                    vertices=fragment_vertices(rng, size, kind),
                    radius=size * 0.28,
                    restitution={"glass": 0.28, "paint": 0.16, "trim": 0.19, "chrome": 0.24, "amber": 0.22}[kind],
                    friction=rng.uniform(0.48, 0.68),
                    drag=rng.uniform(0.12, 0.32),
                    material=MATERIALS[kind],
                    life_frames=rng.randint(*life),
                    angle=rng.uniform(0.0, 2.0 * math.pi),
                )
            )
    return bodies


def bodies_for_shot(shot: str) -> list[Body]:
    rng = random.Random({"hit": 26122046, "roll": 26122047, "wreck": 26122048}[shot])
    if shot == "hit":
        return make_event(
            rng,
            37,
            (1058.0, 520.0),
            8.2,
            {"glass": 3, "paint": 4, "trim": 3, "amber": 2, "chrome": 1},
            (1.75, 2.78, -0.42),
            (1.24, 1.22, 0.62),
            (0.055, 0.170),
            (42, 82),
        )
    if shot == "roll":
        first = make_event(
            rng,
            54,
            (482.0, 572.0),
            7.2,
            {"glass": 4, "paint": 4, "trim": 2, "chrome": 1},
            (-0.52, 2.42, -0.18),
            (1.36, 0.82, 0.54),
            (0.052, 0.158),
            (38, 78),
        )
        second = make_event(
            rng,
            83,
            (574.0, 582.0),
            7.5,
            {"glass": 3, "paint": 3, "trim": 2},
            (0.28, 1.58, -0.24),
            (0.90, 0.48, 0.40),
            (0.046, 0.132),
            (32, 58),
        )
        hero_trim = make_event(
            rng,
            54,
            (500.0, 566.0),
            7.0,
            {"trim": 1, "chrome": 1, "amber": 2},
            (-0.78, 3.05, -0.32),
            (1.22, 0.46, 0.32),
            (0.180, 0.285),
            (48, 76),
        )
        roof_trim = make_event(
            rng,
            83,
            (606.0, 578.0),
            7.3,
            {"trim": 1, "chrome": 1, "amber": 1},
            (-0.18, 2.22, -0.28),
            (0.92, 0.44, 0.34),
            (0.145, 0.235),
            (38, 62),
        )
        return first + second + hero_trim + roof_trim
    return make_event(
        rng,
        50,
        (662.0, 646.0),
        8.1,
        {"glass": 1, "paint": 2, "trim": 1},
        (-0.18, 0.24, 0.05),
        (0.34, 0.16, 0.22),
        (0.028, 0.07),
        (42, 74),
    )


def alpha_polygon(frame: np.ndarray, points: np.ndarray, color: tuple[int, int, int], alpha: float) -> None:
    overlay = np.zeros_like(frame)
    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    cv2.fillConvexPoly(mask, points, 255, lineType=cv2.LINE_AA)
    overlay[mask > 0] = color
    a = (mask.astype(np.float32) / 255.0 * alpha)[..., None]
    frame[:] = np.clip(frame.astype(np.float32) * (1.0 - a) + overlay.astype(np.float32) * a, 0, 255).astype(np.uint8)


def alpha_polyline(frame: np.ndarray, points: np.ndarray, color: tuple[int, int, int], alpha: float) -> None:
    overlay = np.zeros_like(frame)
    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    cv2.polylines(mask, [points], True, 255, 1, lineType=cv2.LINE_AA)
    overlay[mask > 0] = color
    a = (mask.astype(np.float32) / 255.0 * alpha)[..., None]
    frame[:] = np.clip(frame.astype(np.float32) * (1.0 - a) + overlay.astype(np.float32) * a, 0, 255).astype(np.uint8)


def render_body(frame: np.ndarray, body: Body, index: int, shot_frame: int) -> None:
    if not body.visible(shot_frame):
        return
    age = shot_frame - body.launch_frame
    fade = min(1.0, age / 3.0) * min(1.0, (body.life_frames - age) / 10.0)
    if fade <= 0.0:
        return
    rotation = rotation_matrix(body.axis, body.angle)
    world_vertices = body.position + body.vertices @ rotation.T
    projected = [project(vertex) for vertex in world_vertices]
    if any(point is None for point in projected):
        return
    points = np.array(projected, dtype=np.float64)
    if points[:, 0].max() < -16 or points[:, 0].min() >= WIDTH + 16 or points[:, 1].max() < -16 or points[:, 1].min() >= HEIGHT + 16:
        return

    # Contact shadow is projected onto the road plane and softened. It is
    # intentionally faint on the wet road to avoid a composited "sticker".
    shadow_point = project(np.array([body.position[0], GROUND_Y + 0.004, body.position[2]]))
    if shadow_point is not None and body.position[1] < GROUND_Y + 1.35:
        shadow = np.zeros(frame.shape[:2], dtype=np.uint8)
        height = max(0.0, body.position[1] - GROUND_Y)
        radius = max(2, int(FOCAL * body.radius / max(body.position[2], 0.5) * (1.2 + height * 0.15)))
        cv2.ellipse(
            shadow,
            (int(shadow_point[0]), int(shadow_point[1])),
            (radius * 2, max(1, radius // 2)),
            0,
            0,
            360,
            115,
            -1,
            lineType=cv2.LINE_AA,
        )
        shadow = cv2.GaussianBlur(shadow, (0, 0), max(1.2, radius * 0.55))
        a = (shadow.astype(np.float32) / 255.0 * 0.26 * fade)[..., None]
        frame[:] = np.clip(frame.astype(np.float32) * (1.0 - a), 0, 255).astype(np.uint8)

    # A 180-degree shutter is approximated with four sub-frame silhouettes.
    if body.previous_position is not None:
        delta = body.position - body.previous_position
        for sample in range(3):
            sample_position = body.position - delta * ((3 - sample) / 7.0)
            sample_vertices = sample_position + body.vertices @ rotation.T
            sample_points = [project(vertex) for vertex in sample_vertices]
            if all(point is not None for point in sample_points):
                poly = np.round(np.array(sample_points)).astype(np.int32)
                alpha_polygon(frame, poly, body.material.bgr, body.material.alpha * 0.075 * fade)

    polygon = np.round(points).astype(np.int32)
    alpha_polygon(frame, polygon, body.material.bgr, body.material.alpha * fade)
    alpha_polyline(frame, polygon, body.material.edge_bgr, 0.42 * fade)

    # One brief highlight per object, tied to orientation rather than random
    # per-frame flicker.
    normal = rotation @ np.array([0.0, 0.0, 1.0])
    if abs(float(normal[2])) > 0.58 and body.material.name in {"glass", "chrome", "amber"}:
        p0 = tuple(polygon[index % len(polygon)])
        p1 = tuple(polygon[(index + 1) % len(polygon)])
        highlight = np.array([p0, p1], dtype=np.int32)
        alpha_polyline(frame, highlight, body.material.edge_bgr, 0.28 * fade)


def subtle_hit_damage(frame: np.ndarray, frame_number: int) -> None:
    if not 39 <= frame_number <= 67:
        return
    # A short-lived torn lower trim flap at the actual right-front contact.
    # It rides with the source vehicle only over the approved collision window.
    t = (frame_number - 39) / 28.0
    anchor = np.array([1060.0 - 18.0 * t, 550.0 + 7.0 * t])
    flap = np.array(
        [anchor + (-30, -12), anchor + (16, -7), anchor + (24, 13), anchor + (-12, 18)],
        dtype=np.int32,
    )
    alpha_polygon(frame, flap, (5, 6, 6), 0.80)
    alpha_polyline(frame, flap, (75, 81, 79), 0.48)


def encode_video(input_path: pathlib.Path, output_path: pathlib.Path, shot: str) -> tuple[int, int, float]:
    capture = cv2.VideoCapture(str(input_path))
    if not capture.isOpened():
        raise RuntimeError(f"cannot open {input_path}")
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if (width, height) != (WIDTH, HEIGHT) or abs(fps - FPS) > 0.01:
        raise RuntimeError(f"unexpected source geometry {width}x{height} at {fps} fps")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-r",
        str(int(FPS)),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert encoder.stdin is not None
    bodies = bodies_for_shot(shot)
    frame_number = 0
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if shot == "hit":
                subtle_hit_damage(frame, frame_number)
            for body in bodies:
                body.step(frame_number)
            for index, body in enumerate(sorted(bodies, key=lambda item: item.position[2], reverse=True)):
                render_body(frame, body, index, frame_number)
            encoder.stdin.write(frame.tobytes())
            frame_number += 1
    finally:
        capture.release()
        encoder.stdin.close()
    return_code = encoder.wait()
    if return_code != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {return_code}")
    return frame_number, width, fps


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", type=pathlib.Path, default=pathlib.Path.cwd())
    parser.add_argument("--only", choices=["hit", "roll", "wreck"], action="append")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = args.project_root.resolve()
    takes = root / "research/2026-12-15-redline/outputs/takes"
    output = root / "research/2026-12-15-blackbox/outputs/impact"
    selected: Iterable[str] = args.only or ("hit", "roll", "wreck")
    source_names = {"hit": "46-hit.mp4", "roll": "47-roll.mp4", "wreck": "48-wreck.mp4"}
    for shot in selected:
        frames, width, fps = encode_video(takes / source_names[shot], output / f"{shot}.mp4", shot)
        print(f"{shot}: {frames} frames, {width}px, {fps:.3f} fps")


if __name__ == "__main__":
    main()

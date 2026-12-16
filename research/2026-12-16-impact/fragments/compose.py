#!/usr/bin/env python3
"""Add restrained, deterministic 3D impact fragments to one continuous take.

The simulation uses a calibrated pinhole camera, ballistic particles, ground
collisions and per-frame vehicle occlusion. It never changes source timing,
framing, orientation or pixels outside the fragment overlays.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
import subprocess as sp
import sys
import tempfile

import cv2
import numpy as np

cv2.setNumThreads(1)

HERE = Path(__file__).resolve().parent
FPS = 24
SUBSTEPS = 5
GRAVITY = 9.81


@dataclass
class Particle:
    kind: str
    born: int
    position: np.ndarray
    velocity: np.ndarray
    size_m: float
    restitution: float
    drag: float
    phase: float
    spin: float
    bounces: int = 0
    settled: bool = False


class Camera:
    def __init__(self, values: dict[str, float]):
        self.focal = float(values["focal_px"])
        self.cx = float(values["principal_x_px"])
        self.cy = float(values["horizon_y_px"])
        self.height = float(values["height_m"])

    def unproject(self, x: float, y: float, depth: float) -> np.ndarray:
        return np.array(
            ((x - self.cx) * depth / self.focal,
             depth,
             self.height - (y - self.cy) * depth / self.focal),
            np.float64,
        )

    def project(self, p: np.ndarray) -> tuple[float, float] | None:
        if p[1] <= 0.25:
            return None
        return (
            self.cx + self.focal * p[0] / p[1],
            self.cy + self.focal * (self.height - p[2]) / p[1],
        )


def interpolate_polygon(frame: int, keyframes: dict[str, list[list[int]]]) -> np.ndarray:
    keys = sorted(int(k) for k in keyframes)
    if frame <= keys[0]:
        return np.asarray(keyframes[str(keys[0])], np.float32)
    if frame >= keys[-1]:
        return np.asarray(keyframes[str(keys[-1])], np.float32)
    hi = next(k for k in keys if k >= frame)
    lo = keys[keys.index(hi) - 1]
    a = (frame - lo) / (hi - lo)
    left = np.asarray(keyframes[str(lo)], np.float32)
    right = np.asarray(keyframes[str(hi)], np.float32)
    if left.shape != right.shape:
        return left if a < 0.5 else right
    return left * (1.0 - a) + right * a


def particle_inventory(config: dict) -> list[Particle]:
    rng = np.random.default_rng(int(config["seed"]))
    camera = Camera(config["camera"])
    emitter = config["emitter"]
    origin = camera.unproject(
        float(emitter["screen_x_px"]),
        float(emitter["screen_y_px"]),
        float(emitter["depth_m"]),
    )
    forward = float(emitter["camera_relative_forward_mps"])
    contact = int(config["contact_frame"])
    particles: list[Particle] = []
    for kind, count in config["counts"].items():
        for _ in range(int(count)):
            glass = kind == "glass"
            # A narrow release window avoids the synthetic look of one radial burst.
            born = contact + int(rng.choice((0, 0, 1, 1, 2, 3, 4)))
            p = origin + rng.normal(0.0, (0.035, 0.025, 0.045), 3)
            if glass:
                velocity = np.array(
                    (rng.normal(-0.50, 0.34),
                     forward + rng.normal(0.0, 0.42),
                     rng.uniform(0.38, 1.85)),
                    np.float64,
                )
                size = rng.uniform(0.006, 0.019)
                restitution, drag = 0.27, 0.30
            else:
                velocity = np.array(
                    (rng.normal(-0.36, 0.26),
                     forward + rng.normal(0.0, 0.30),
                     rng.uniform(0.26, 1.15)),
                    np.float64,
                )
                size = rng.uniform(0.030, 0.070)
                restitution, drag = 0.15, 0.44
            particles.append(
                Particle(kind, born, p, velocity, size, restitution, drag,
                         rng.uniform(0, math.tau), rng.uniform(-14, 14))
            )
    return particles


def advance(particle: Particle, dt: float) -> None:
    if particle.settled:
        return
    particle.velocity[2] -= GRAVITY * dt
    particle.velocity *= math.exp(-particle.drag * dt)
    particle.position += particle.velocity * dt
    if particle.position[2] >= 0.0:
        return
    particle.position[2] = 0.0
    particle.bounces += 1
    particle.velocity[2] = abs(particle.velocity[2]) * particle.restitution
    particle.velocity[:2] *= 0.67 if particle.kind == "glass" else 0.54
    if particle.bounces >= 3 or (
        abs(particle.velocity[2]) < 0.18 and np.linalg.norm(particle.velocity[:2]) < 0.24
    ):
        particle.velocity[:] = 0.0
        particle.settled = True


def rgba_over(frame: np.ndarray, overlay: np.ndarray) -> np.ndarray:
    alpha = overlay[:, :, 3:4].astype(np.float32) / 255.0
    composed = frame.astype(np.float32) * (1.0 - alpha) + overlay[:, :, :3] * alpha
    return np.uint8(np.clip(composed, 0, 255))


def add_fragment(
    overlay: np.ndarray,
    camera: Camera,
    particle: Particle,
    previous: np.ndarray,
    occlusion: np.ndarray,
) -> None:
    current = camera.project(particle.position)
    old = camera.project(previous)
    if current is None or old is None:
        return
    x, y = current
    if not (-16 <= x < overlay.shape[1] + 16 and -16 <= y < overlay.shape[0] + 16):
        return
    point = (int(round(x)), int(round(y)))
    masked = cv2.pointPolygonTest(occlusion, point, False) >= 0
    # A shard must clear the body surface before it can be visible through it.
    surface_depth = 5.72
    if masked and particle.position[1] >= surface_depth:
        return
    radius = max(1, int(round(camera.focal * particle.size_m / particle.position[1])))
    if particle.kind == "glass":
        brightness = 118 + int(40 * (0.5 + 0.5 * math.sin(particle.phase)))
        color = (brightness, min(184, brightness + 14), min(191, brightness + 20), 82)
        old_point = (
            int(round(x + (old[0] - x) * 0.42)),
            int(round(y + (old[1] - y) * 0.42)),
        )
        cv2.line(overlay, old_point, point, color, max(1, radius), cv2.LINE_AA)
        angle = particle.phase + particle.spin * 0.015
        tip = (
            int(round(x + math.cos(angle) * radius * 1.8)),
            int(round(y + math.sin(angle) * radius * 1.8)),
        )
        side = (
            int(round(x + math.cos(angle + 2.2) * max(1, radius))),
            int(round(y + math.sin(angle + 2.2) * max(1, radius))),
        )
        cv2.fillConvexPoly(overlay, np.int32([point, tip, side]), color, cv2.LINE_AA)
    else:
        color = (25, 28, 31, 205)
        old_point = (
            int(round(x + (old[0] - x) * 0.55)),
            int(round(y + (old[1] - y) * 0.55)),
        )
        cv2.line(overlay, old_point, point, color, max(2, radius), cv2.LINE_AA)
        angle = particle.phase + particle.spin * 0.025
        corners = []
        for offset in (-0.9, -0.1, 0.9, 1.7):
            corners.append(
                (int(round(x + math.cos(angle + offset) * radius * 1.5)),
                 int(round(y + math.sin(angle + offset) * radius)))
            )
        cv2.fillConvexPoly(overlay, np.int32(corners), color, cv2.LINE_AA)

    ground = particle.position.copy()
    ground[2] = 0.0
    shadow = camera.project(ground)
    if shadow is None:
        return
    shadow_alpha = int(44 * math.exp(-particle.position[2] / 0.42))
    if shadow_alpha > 3:
        cv2.ellipse(
            overlay,
            (int(shadow[0]), int(shadow[1] + 1)),
            (max(1, radius * 2), max(1, radius // 2)),
            0,
            0,
            360,
            (8, 9, 10, shadow_alpha),
            -1,
            cv2.LINE_AA,
        )
    if particle.position[2] < 0.055 and particle.kind == "glass":
        cv2.line(
            overlay,
            (point[0], point[1] + 2),
            (point[0], point[1] + 2 + max(1, radius)),
            (118, 134, 139, 28),
            1,
            cv2.LINE_AA,
        )


def draw_frame(
    frame: np.ndarray,
    frame_number: int,
    particles: list[Particle],
    camera: Camera,
    config: dict,
) -> np.ndarray:
    if frame_number < int(config["contact_frame"]):
        return frame
    overlay = np.zeros((*frame.shape[:2], 4), np.uint8)
    polygon = interpolate_polygon(frame_number, config["vehicle_occlusion_polygons"])
    polygon_i = np.int32(np.round(polygon))
    for particle in particles:
        if frame_number < particle.born:
            continue
        previous = particle.position.copy()
        for _ in range(SUBSTEPS):
            advance(particle, 1.0 / (FPS * SUBSTEPS))
        add_fragment(overlay, camera, particle, previous, polygon_i)
    return rgba_over(frame, overlay)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def render(config_path: Path) -> None:
    config = json.loads(config_path.read_text())
    source = (config_path.parent / config["input"]).resolve()
    output = (config_path.parent / config["output"]).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    capture = cv2.VideoCapture(str(source), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    if not capture.isOpened():
        raise RuntimeError(f"cannot open {source.name}")
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = capture.get(cv2.CAP_PROP_FPS)
    if (width, height, round(fps)) != (1344, 768, FPS):
        raise ValueError(f"unexpected input format {(width, height, fps)}")
    camera = Camera(config["camera"])
    particles = particle_inventory(config)
    ffmpeg = os.environ.get("FFMPEG", "ffmpeg")
    with tempfile.TemporaryDirectory(prefix="fragments-", dir=str(output.parent)) as temp_dir:
        silent = Path(temp_dir) / "silent.mp4"
        encoder = sp.Popen(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
             "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}",
             "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-threads", "1",
             "-preset", "fast", "-crf", "13", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(silent)],
            stdin=sp.PIPE,
        )
        for frame_number in range(frames):
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError(f"decode ended at frame {frame_number}")
            result = draw_frame(frame, frame_number, particles, camera, config)
            assert encoder.stdin is not None
            encoder.stdin.write(result.tobytes())
        capture.release()
        assert encoder.stdin is not None
        encoder.stdin.close()
        if encoder.wait() != 0:
            raise RuntimeError("video encode failed")
        partial = output.with_suffix(".tmp.mp4")
        partial.unlink(missing_ok=True)
        mux = sp.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
             "-i", str(silent), "-i", str(source), "-map", "0:v:0", "-map", "1:a:0?",
             "-c:v", "copy", "-c:a", "copy", "-map_metadata", "-1",
             "-movflags", "+faststart", str(partial)],
            check=False,
        )
        if mux.returncode:
            raise RuntimeError("audio mux failed")
        partial.replace(output)
    record = {
        "input": source.name,
        "input_sha256": sha256(source),
        "output": output.name,
        "output_sha256": sha256(output),
        "frames": frames,
        "fps": FPS,
        "size": [width, height],
        "contact_frame": int(config["contact_frame"]),
        "glass": int(config["counts"]["glass"]),
        "trim": int(config["counts"]["trim"]),
        "seed": int(config["seed"]),
    }
    (config_path.parent / "outputs" / "render.json").write_text(
        json.dumps(record, indent=2) + "\n"
    )
    print(json.dumps(record, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path, nargs="?", default=HERE / "calibration.json")
    return parser.parse_args()


if __name__ == "__main__":
    render(parse_args().config.resolve())

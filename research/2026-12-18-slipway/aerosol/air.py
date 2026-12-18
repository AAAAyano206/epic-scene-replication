"""Camera-aware road spray and collision debris for the 120 Hz master.

All particles live in the Switchyard world coordinate system.  This pass does
not invent a collision or move a vehicle.  Emission is derived from wheel
motion in ``state.npz`` and from impulses in ``events.json``.  The caller must
pass a Blender Z distance image in metres so foreground geometry can occlude
the particles.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import cv2
import numpy as np


MASTER_START = 51 * 120
MASTER_END = 64 * 120
SENSOR_WIDTH_MM = 36.0


@dataclass(frozen=True)
class Cloud:
    birth: np.ndarray
    origin: np.ndarray
    velocity: np.ndarray
    size: np.ndarray
    life: np.ndarray
    alpha: np.ndarray
    kind: np.ndarray


class Air:
    """Render restrained, depth-tested particles over a BGR Blender frame."""

    def __init__(self, camera_path: str | Path, physics_dir: str | Path):
        camera = np.load(camera_path)
        self.world = np.asarray(camera["world"], dtype=np.float64)
        self.lens = np.asarray(camera["lens"], dtype=np.float64)
        if self.world.shape != (MASTER_END - MASTER_START, 4, 4):
            raise ValueError(f"unexpected camera matrices: {self.world.shape}")

        physics_dir = Path(physics_dir)
        pack = np.load(physics_dir / "state.npz")
        self.state = np.asarray(pack["state"], dtype=np.float64)
        self.names = [str(name) for name in pack["names"]]
        if int(pack["hz"]) != 120 or len(self.state) <= MASTER_END:
            raise ValueError("the particle pass requires the continuous 120 Hz replay")
        self.velocity = np.gradient(self.state[:, :, :3], axis=0) * 120.0
        events = json.loads((physics_dir / "events.json").read_text())
        if isinstance(events, dict):
            events = events["events"]
        self.cloud = self._build_impacts(events)
        self.last_stats: dict[str, float | int] = {}

    @staticmethod
    def _seed(event: dict, salt: int) -> int:
        return (round(float(event["t"]) * 120) * 2654435761 + salt) & 0xFFFFFFFF

    def _build_impacts(self, events: list[dict]) -> Cloud:
        births: list[np.ndarray] = []
        origins: list[np.ndarray] = []
        velocities: list[np.ndarray] = []
        sizes: list[np.ndarray] = []
        lives: list[np.ndarray] = []
        alphas: list[np.ndarray] = []
        kinds: list[np.ndarray] = []
        for event in events:
            tick = round(float(event["t"]) * 120)
            impulse = float(event.get("impulse", event.get("peak_step_impulse", 0)))
            if not (MASTER_START <= tick < MASTER_END) or impulse < 2600:
                continue
            q = float(np.clip(impulse / 30000.0, 0.2, 1.15))
            point = np.asarray(event["point"], dtype=np.float64)
            ids = [self.names.index(event[key]) for key in ("a", "b") if event[key] in self.names]
            carrier = self.velocity[tick, ids, :2].mean(axis=0) if ids else np.zeros(2)

            def add(kind: int, count: int, salt: int, z: tuple[float, float],
                    xy_sigma: float, speed: tuple[float, float], vertical: tuple[float, float],
                    size: tuple[float, float], life: tuple[float, float], alpha: tuple[float, float],
                    delay: tuple[float, float] = (0.0, 0.10)) -> None:
                rng = np.random.default_rng(self._seed(event, salt))
                direction = rng.normal(size=(count, 2))
                direction /= np.maximum(np.linalg.norm(direction, axis=1, keepdims=True), 1e-6)
                magnitude = rng.uniform(*speed, count) * np.sqrt(q)
                velocity = np.c_[direction * magnitude[:, None] + carrier * 0.18,
                                 rng.uniform(*vertical, count)]
                origin = np.tile(point, (count, 1))
                origin[:, :2] += rng.normal(0, xy_sigma, (count, 2))
                origin[:, 2] += rng.uniform(*z, count)
                births.append(tick + rng.uniform(*delay, count) * 120)
                origins.append(origin)
                velocities.append(velocity)
                sizes.append(rng.uniform(*size, count))
                lives.append(rng.uniform(*life, count))
                alphas.append(rng.uniform(*alpha, count))
                kinds.append(np.full(count, kind, dtype=np.uint8))

            # Kind 0 is impact haze, 1 sparks, 2 tempered glass.  The brightest
            # particles are deliberately sparse, leaving the actual contact readable.
            add(0, int(36 + 42 * q), 11, (0.02, 0.26), 0.18,
                (0.25, 2.2), (0.25, 1.8), (0.045, 0.15), (0.35, 0.78), (0.07, 0.18))
            add(1, int(24 + 56 * q), 23, (0.01, 0.20), 0.11,
                (2.0, 9.5), (1.2, 6.2), (0.006, 0.018), (0.25, 0.68), (0.40, 0.91),
                (0.0, 0.055))
            add(2, int(34 + 78 * q), 37, (0.50, 1.38), 0.31,
                (1.1, 6.5), (0.8, 5.0), (0.008, 0.032), (0.42, 1.05), (0.21, 0.63),
                (0.035, 0.18))

        if not births:
            empty = np.empty((0,), dtype=np.float64)
            return Cloud(empty, np.empty((0, 3)), np.empty((0, 3)), empty, empty, empty,
                         np.empty((0,), dtype=np.uint8))
        return Cloud(*(np.concatenate(values) for values in
                       (births, origins, velocities, sizes, lives, alphas, kinds)))

    @staticmethod
    def _hash01(tick: np.ndarray, lane: np.ndarray, salt: int) -> np.ndarray:
        value = np.sin(tick * 12.9898 + lane * 78.233 + salt * 19.19) * 43758.5453
        return value - np.floor(value)

    def _road_spray(self, frame: int) -> tuple[np.ndarray, ...]:
        # Thirty births per second per rear tyre are enough at 120 Hz because each
        # droplet persists across many frames.  This avoids a noisy white curtain.
        ticks = np.arange(max(MASTER_START, frame - 84 + (-frame) % 4), frame + 1, 4, dtype=np.int32)
        if not len(ticks):
            return tuple(np.empty((0, 3)) if i < 2 else np.empty((0,)) for i in range(6))
        rows = []
        for car in (0, 1):
            state = self.state[ticks, car]
            speed = np.linalg.norm(self.velocity[ticks, car, :2], axis=1)
            upright = (np.cos(state[:, 4]) > 0.82) & (np.cos(state[:, 5]) > 0.82)
            valid = (speed > 4.0) & (state[:, 2] < 0.24) & upright
            for side in (-1.0, 1.0):
                lane = car * 2 + int(side > 0)
                yaw = state[:, 3]
                x, y = side * 0.81, -1.43
                origin = state[:, :3].copy()
                origin[:, 0] += x * np.cos(yaw) - y * np.sin(yaw)
                origin[:, 1] += x * np.sin(yaw) + y * np.cos(yaw)
                origin[:, 2] = 0.045
                r0 = self._hash01(ticks, lane, 3)
                r1 = self._hash01(ticks, lane, 7)
                r2 = self._hash01(ticks, lane, 13)
                tangent = np.c_[-np.sin(yaw), np.cos(yaw)]
                lateral = np.c_[np.cos(yaw), np.sin(yaw)]
                velocity = np.c_[self.velocity[ticks, car, :2] * (0.09 + 0.14 * r0[:, None])
                                 - tangent * (0.3 + 0.9 * r1[:, None])
                                 + lateral * side * (0.2 + 0.6 * r2[:, None]),
                                 0.34 + 1.25 * r1]
                rows.append((ticks[valid], origin[valid], velocity[valid],
                             0.014 + 0.045 * r2[valid], 0.12 + 0.17 * r0[valid]))
        if not rows:
            return tuple(np.empty((0, 3)) if i < 2 else np.empty((0,)) for i in range(6))
        birth, origin, velocity, size, alpha = map(np.concatenate, zip(*rows))
        age = (frame - birth) / 120.0
        position = origin + velocity * age[:, None]
        position[:, 2] = np.maximum(0.012, position[:, 2] + 0.19 * age - 1.85 * age * age)
        velocity = velocity.copy()
        velocity[:, 2] += 0.19 - 3.7 * age
        fade = np.clip(1 - age / 0.70, 0, 1)
        return position, velocity, size * (1 + 1.8 * age), alpha * fade, age, birth

    def _impact_particles(self, frame: int) -> tuple[np.ndarray, ...]:
        age = (frame - self.cloud.birth) / 120.0
        valid = (age >= 0) & (age < self.cloud.life)
        age = age[valid]
        origin = self.cloud.origin[valid]
        velocity = self.cloud.velocity[valid].copy()
        kind = self.cloud.kind[valid]
        position = origin.copy()
        ballistic = kind != 0
        position[ballistic] += velocity[ballistic] * age[ballistic, None]
        position[ballistic, 2] -= 4.905 * age[ballistic] ** 2
        velocity[ballistic, 2] -= 9.81 * age[ballistic]
        haze = ~ballistic
        drag = (1 - np.exp(-2.8 * age[haze])) / 2.8
        position[haze] += velocity[haze] * drag[:, None]
        position[haze, 2] += 0.34 * age[haze]
        position[:, 2] = np.maximum(position[:, 2], 0.012)
        fade = np.clip(1 - age / self.cloud.life[valid], 0, 1)
        return (position, velocity, self.cloud.size[valid] * (1 + 1.7 * age),
                self.cloud.alpha[valid] * fade, kind, age)

    def _project(self, points: np.ndarray, frame: int, width: int, height: int):
        index = frame - MASTER_START
        matrix = self.world[index]
        relative = points - matrix[:3, 3]
        view = relative @ matrix[:3, :3]
        forward = -view[:, 2]
        focal = self.lens[index] * width / SENSOR_WIDTH_MM
        pixels = np.c_[width * 0.5 + view[:, 0] / np.maximum(forward, 1e-5) * focal,
                       height * 0.5 - view[:, 1] / np.maximum(forward, 1e-5) * focal]
        distance = np.linalg.norm(relative, axis=1)
        return pixels, distance, forward, focal

    @staticmethod
    def _visible(pixels: np.ndarray, distance: np.ndarray, forward: np.ndarray,
                 depth: np.ndarray, width: int, height: int) -> np.ndarray:
        x = np.rint(pixels[:, 0]).astype(np.int32)
        y = np.rint(pixels[:, 1]).astype(np.int32)
        valid = (forward > 0.12) & (x >= 1) & (x < width - 1) & (y >= 1) & (y < height - 1)
        idx = np.flatnonzero(valid)
        if len(idx):
            z = depth[y[idx], x[idx]]
            # Blender's Z pass is camera-to-surface distance.  Missing sky is
            # accepted, while opaque foreground gets a small edge tolerance.
            clear = (~np.isfinite(z)) | (z <= 0) | (distance[idx] <= z + 0.16)
            valid[idx] &= clear
        return valid

    @staticmethod
    def _blend(image: np.ndarray, colour: np.ndarray, alpha: np.ndarray) -> np.ndarray:
        a = np.clip(alpha[..., None], 0, 0.82)
        return np.clip(image.astype(np.float32) * (1 - a) + colour * a, 0, 255).astype(np.uint8)

    def apply(self, frame_index_6120_to_7679: int, bgr_uint8_image: np.ndarray,
              z_distance_float32_meters: np.ndarray) -> np.ndarray:
        """Return a new BGR frame with depth-tested, world-space particles."""
        frame = int(frame_index_6120_to_7679)
        if not (MASTER_START <= frame < MASTER_END):
            raise ValueError(f"frame outside master segment: {frame}")
        image = np.asarray(bgr_uint8_image)
        depth = np.asarray(z_distance_float32_meters, dtype=np.float32)
        if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3:
            raise ValueError("image must be HxWx3 uint8 BGR")
        if depth.shape != image.shape[:2]:
            raise ValueError("depth must match the image dimensions")
        height, width = image.shape[:2]
        result = image.copy()
        stats = {"spray": 0, "haze": 0, "sparks": 0, "glass": 0, "occluded": 0}

        spray = self._road_spray(frame)
        impact = self._impact_particles(frame)
        groups = [
            (spray[:4], np.zeros(len(spray[0]), dtype=np.uint8) + 3),
            (impact[:4], impact[4]),
        ]
        for (position, velocity, size, opacity), kind in groups:
            if not len(position):
                continue
            pixels, distance, forward, focal = self._project(position, frame, width, height)
            prior, *_ = self._project(position - velocity / 240.0, frame, width, height)
            visible = self._visible(pixels, distance, forward, depth, width, height)
            stats["occluded"] += int(len(visible) - visible.sum())
            order = np.argsort(distance)[::-1]
            soft_rgb = np.zeros_like(result, dtype=np.float32)
            soft_a = np.zeros((height, width), dtype=np.float32)
            sharp_rgb = np.zeros_like(result, dtype=np.float32)
            sharp_a = np.zeros((height, width), dtype=np.float32)
            for j in order:
                if not visible[j] or opacity[j] < 0.005:
                    continue
                k = int(kind[j])
                centre = tuple(np.rint(pixels[j]).astype(int))
                tail = tuple(np.rint(prior[j]).astype(int))
                radius = int(np.clip(size[j] * focal / forward[j], 1, 15))
                if k == 0:
                    colour = (142.0, 151.0, 156.0)
                    cv2.circle(soft_rgb, centre, radius, colour, -1, cv2.LINE_AA)
                    cv2.circle(soft_a, centre, radius, float(opacity[j]), -1, cv2.LINE_AA)
                    stats["haze"] += 1
                elif k == 1:
                    colour = (18.0, 142.0, 255.0)
                    cv2.line(sharp_rgb, tail, centre, colour, max(1, radius), cv2.LINE_AA)
                    cv2.line(sharp_a, tail, centre, float(opacity[j]), max(1, radius), cv2.LINE_AA)
                    stats["sparks"] += 1
                elif k == 2:
                    d = np.asarray(centre) - np.asarray(tail)
                    normal = np.array([-d[1], d[0]], dtype=float)
                    normal /= max(1.0, np.linalg.norm(normal))
                    tri = np.array([centre, tail, np.asarray(centre) + normal * max(1, radius)], np.int32)
                    cv2.fillConvexPoly(sharp_rgb, tri, (224.0, 235.0, 238.0), cv2.LINE_AA)
                    cv2.fillConvexPoly(sharp_a, tri, float(opacity[j]), cv2.LINE_AA)
                    stats["glass"] += 1
                else:
                    colour = (194.0, 203.0, 207.0)
                    cv2.line(soft_rgb, tail, centre, colour, max(1, radius), cv2.LINE_AA)
                    cv2.line(soft_a, tail, centre, float(opacity[j]), max(1, radius), cv2.LINE_AA)
                    stats["spray"] += 1
            if soft_a.max() > 0:
                sigma = 1.15
                soft_rgb = cv2.GaussianBlur(soft_rgb, (0, 0), sigma)
                soft_a = cv2.GaussianBlur(soft_a, (0, 0), sigma)
                result = self._blend(result, soft_rgb, soft_a)
            if sharp_a.max() > 0:
                result = self._blend(result, sharp_rgb, sharp_a)
        self.last_stats = stats
        return result

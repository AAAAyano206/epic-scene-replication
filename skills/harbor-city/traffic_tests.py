"""Regression tests and audit writer for :mod:`traffic`."""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import traffic  # noqa: E402


def _corners(actor: dict[str, object]) -> list[tuple[float, float]]:
    length, width = traffic.DIMENSIONS[str(actor["kind"])]
    yaw = float(actor["yaw"])
    # Blender Z rotation convention for a model whose local +Y is forward.
    forward = (-math.sin(yaw), math.cos(yaw))
    right = (math.cos(yaw), math.sin(yaw))
    return [
        (
            float(actor["x"])
            + forward[0] * length * sy / 2
            + right[0] * width * sx / 2,
            float(actor["y"])
            + forward[1] * length * sy / 2
            + right[1] * width * sx / 2,
        )
        for sx, sy in ((-1, -1), (-1, 1), (1, 1), (1, -1))
    ]


def _overlap(a: dict[str, object], b: dict[str, object], margin: float = 0.05) -> bool:
    aa, bb = _corners(a), _corners(b)
    axes = []
    for corners in (aa, bb):
        for index in (0, 1):
            dx = corners[index + 1][0] - corners[index][0]
            dy = corners[index + 1][1] - corners[index][1]
            length = math.hypot(dx, dy)
            axes.append((-dy / length, dx / length))
    for axis in axes:
        pa = [x * axis[0] + y * axis[1] for x, y in aa]
        pb = [x * axis[0] + y * axis[1] for x, y in bb]
        if max(pa) + margin <= min(pb) or max(pb) + margin <= min(pa):
            return False
    return True


def audit() -> dict[str, object]:
    started = time.perf_counter()
    frames = [i / traffic.FPS for i in range(traffic.FPS * 6 + 1)]
    collision_counts: dict[str, int] = {}
    timings: dict[str, float] = {}
    for count in (20, 50, 100, 120, 150):
        began = time.perf_counter()
        collisions = 0
        for t in frames:
            fleet = traffic.scene(t, count=count)
            for i, a in enumerate(fleet):
                for b in fleet[i + 1 :]:
                    collisions += int(_overlap(a, b))
        collision_counts[str(count)] = collisions
        timings[str(count)] = time.perf_counter() - began

    base = {t: {a["id"]: a for a in traffic.scene(t, 100)} for t in frames}
    delayed = {
        t: {a["id"]: a for a in traffic.scene(t, 100, delay=1.0)} for t in frames
    }
    unaffected = ["black"] + [key for key in base[0.0] if key.startswith("oncoming-")]
    max_unaffected_change = max(
        abs(float(base[t][key][field]) - float(delayed[t][key][field]))
        for t in frames
        for key in unaffected
        for field in ("x", "y", "speed")
    )

    def first_brake(
        actor_id: str, data: dict[float, dict[str, dict[str, object]]]
    ) -> float:
        return next(t for t in frames if bool(data[t][actor_id]["brake"]))

    hero = {t: {a["id"]: a for a in traffic.scene(t, 20)} for t in frames}

    def longitudinal_clearance(t: float, rear_id: str, front_id: str) -> float:
        rear = hero[t][rear_id]
        front = hero[t][front_id]
        half_lengths = (
            sum(traffic.DIMENSIONS[str(actor["kind"])][0] for actor in (rear, front))
            / 2
        )
        return float(front["y"]) - float(rear["y"]) - half_lengths

    return {
        "api": "scene(t, count=20, delay=0.0, seed=137)",
        "frames_per_case": len(frames),
        "collision_counts": collision_counts,
        "seconds_per_case": timings,
        "main": {
            "initial_ids": [a["id"] for a in traffic.scene(0.0, 4)],
            "red_brake_s": first_brake("red", base),
            "silver_brake_s": first_brake("silver", base),
            "red_delayed_brake_s": first_brake("red", delayed),
            "silver_delayed_brake_s": first_brake("silver", delayed),
            "black_passes_red_between_s": [
                t
                for t in frames
                if float(base[t]["black"]["y"]) >= float(base[t]["red"]["y"])
            ][0],
            "max_unaffected_delay_change_m_or_mps": max_unaffected_change,
            "bus_peak_heading_deg": max(
                abs(math.degrees(float(base[t]["bus"]["yaw"]))) for t in frames
            ),
        },
        "left_lane_hero": {
            "rear_id": "f-left--01",
            "rear_color": hero[0.0]["f-left--01"]["color"],
            "front_id": "f-left-+01",
            "front_color": hero[0.0]["f-left-+01"]["color"],
            "rear_never_passes_black": all(
                float(hero[t]["f-left--01"]["y"]) < float(hero[t]["black"]["y"])
                for t in frames
            ),
            "black_never_passes_front": all(
                float(hero[t]["black"]["y"]) < float(hero[t]["f-left-+01"]["y"])
                for t in frames
            ),
            "minimum_rear_clearance_m": min(
                longitudinal_clearance(t, "f-left--01", "black") for t in frames
            ),
            "minimum_front_clearance_m": min(
                longitudinal_clearance(t, "black", "f-left-+01") for t in frames
            ),
        },
        "bounds_150": {
            "main_y_min": min(
                float(actor["y"])
                for t in frames
                for actor in traffic.scene(t, 150)
                if not str(actor["id"]).startswith(("cross-", "cross-far-"))
            ),
            "main_y_max": max(
                float(actor["y"])
                for t in frames
                for actor in traffic.scene(t, 150)
                if not str(actor["id"]).startswith(("cross-", "cross-far-"))
            ),
            "cross_abs_x_min": min(
                abs(float(actor["x"]))
                for t in frames
                for actor in traffic.scene(t, 150)
                if str(actor["id"]).startswith(("cross-", "cross-far-"))
            ),
            "cross_abs_x_max": max(
                abs(float(actor["x"]))
                for t in frames
                for actor in traffic.scene(t, 150)
                if str(actor["id"]).startswith(("cross-", "cross-far-"))
            ),
        },
        "seed": {
            "main_unchanged": traffic.scene(3.0, 4, seed=137)
            == traffic.scene(3.0, 4, seed=991),
            "background_changed": traffic.scene(3.0, 20, seed=137)[4:]
            != traffic.scene(3.0, 20, seed=991)[4:],
        },
        "crash": {
            "inactive_before_impact": not bool(traffic.crash(1.0)["active"]),
            "active_after_impact": bool(traffic.crash(1.5)["active"]),
            "debris_count": len(traffic.crash(1.5)["debris"]),
        },
        "known_limits": [
            "Collision clearance is sampled at 24 fps; it is not a continuous-time proof.",
            "Motion is deterministic kinematics, without tire, suspension, or rigid-body dynamics.",
            "The 100+ vehicle stress cases include moving cross-street departures outside the hero-camera action area.",
            "The crash branch supplies ballistic and rollover poses; mesh fracture is authored by the renderer.",
        ],
        "elapsed_s": time.perf_counter() - started,
    }


class TrafficTests(unittest.TestCase):
    def test_contract_and_determinism(self) -> None:
        expected = ["red", "black", "silver", "bus"]
        for count in (4, 20, 50, 100, 120, 150):
            first = traffic.scene(2.5, count=count)
            self.assertEqual([a["id"] for a in first[:4]], expected)
            self.assertEqual(first, traffic.scene(2.5, count=count))
            self.assertEqual(len({a["id"] for a in first}), count)
            for actor in first:
                self.assertRegex(str(actor["color"]), r"^[0-9a-f]{6}$")
                self.assertIn(actor["kind"], traffic.DIMENSIONS)

    def test_main_event_and_delay(self) -> None:
        base = {a["id"]: a for a in traffic.scene(0.0, 20)}
        end = {a["id"]: a for a in traffic.scene(6.0, 20)}
        self.assertEqual(base["red"]["y"], -22.0)
        self.assertLess(float(base["black"]["y"]), float(base["red"]["y"]))
        self.assertGreater(float(end["black"]["y"]), float(end["red"]["y"]))
        self.assertTrue({a["id"]: a for a in traffic.scene(1.5, 4)}["red"]["brake"])
        self.assertFalse(
            {a["id"]: a for a in traffic.scene(1.5, 4, delay=1.0)}["red"]["brake"]
        )
        bus_start = {a["id"]: a for a in traffic.scene(0.0, 4)}["bus"]
        bus_mid = {a["id"]: a for a in traffic.scene(1.5, 4)}["bus"]
        bus_end = {a["id"]: a for a in traffic.scene(3.0, 4)}["bus"]
        self.assertEqual(bus_start["yaw"], 0.0)
        self.assertGreater(float(bus_mid["yaw"]), 0.0)
        self.assertLessEqual(float(bus_mid["yaw"]), math.radians(16.5))
        self.assertEqual(bus_end["yaw"], 0.0)
        for t in (0.0, 1.0, 3.0, 6.0):
            normal = {a["id"]: a for a in traffic.scene(t, 100)}
            delayed = {a["id"]: a for a in traffic.scene(t, 100, delay=1.0)}
            self.assertEqual(normal["black"], delayed["black"])
            for actor_id in normal:
                if actor_id.startswith("oncoming-"):
                    self.assertEqual(normal[actor_id], delayed[actor_id])

    def test_left_lane_order_and_frozen_colors(self) -> None:
        minimum_rear_clearance = math.inf
        minimum_front_clearance = math.inf
        for frame in range(traffic.FPS * 6 + 1):
            actors = {a["id"]: a for a in traffic.scene(frame / traffic.FPS, 20)}
            black = actors["black"]
            rear = actors["f-left--01"]
            front = actors["f-left-+01"]
            self.assertLess(float(rear["y"]), float(black["y"]))
            self.assertLess(float(black["y"]), float(front["y"]))
            rear_lengths = (
                sum(
                    traffic.DIMENSIONS[str(actor["kind"])][0] for actor in (rear, black)
                )
                / 2
            )
            front_lengths = (
                sum(
                    traffic.DIMENSIONS[str(actor["kind"])][0]
                    for actor in (black, front)
                )
                / 2
            )
            minimum_rear_clearance = min(
                minimum_rear_clearance,
                float(black["y"]) - float(rear["y"]) - rear_lengths,
            )
            minimum_front_clearance = min(
                minimum_front_clearance,
                float(front["y"]) - float(black["y"]) - front_lengths,
            )
        self.assertGreater(minimum_rear_clearance, 6.0)
        self.assertGreater(minimum_front_clearance, 6.0)
        actors = {a["id"]: a for a in traffic.scene(3.0, 20)}
        self.assertEqual(actors["f-left--01"]["color"], "6d7f7c")
        self.assertEqual(actors["f-left-+01"]["color"], "69737d")

    def test_no_collision_sampled_at_24_fps(self) -> None:
        for count in (20, 50, 100, 120, 150):
            for frame in range(traffic.FPS * 6 + 1):
                fleet = traffic.scene(frame / traffic.FPS, count=count)
                for index, a in enumerate(fleet):
                    for b in fleet[index + 1 :]:
                        self.assertFalse(
                            _overlap(a, b), (count, frame, a["id"], b["id"])
                        )

    def test_seed_boundary(self) -> None:
        self.assertEqual(
            traffic.scene(3.0, 4, seed=137), traffic.scene(3.0, 4, seed=991)
        )
        self.assertNotEqual(
            traffic.scene(3.0, 20, seed=137)[4:], traffic.scene(3.0, 20, seed=991)[4:]
        )

    def test_main_road_extent_and_maximum_count(self) -> None:
        for frame in range(traffic.FPS * 6 + 1):
            fleet = traffic.scene(frame / traffic.FPS, 150)
            self.assertEqual(len(fleet), 150)
            for actor in fleet:
                if str(actor["id"]).startswith(("cross-", "cross-far-")):
                    self.assertGreater(abs(float(actor["x"])), 14.0)
                    self.assertLess(abs(float(actor["x"])), 78.0)
                else:
                    self.assertGreater(float(actor["y"]), -152.0)
                    self.assertLessEqual(float(actor["y"]), 155.0)

    def test_crash_is_separate_and_ballistic(self) -> None:
        self.assertFalse(traffic.crash(1.0)["active"])
        self.assertTrue(traffic.crash(1.5)["active"])
        self.assertEqual(len(traffic.crash(2.0)["debris"]), 18)
        self.assertGreater(float(traffic.crash(1.35)["vehicle"]["z"]), 0.0)
        self.assertEqual(traffic.crash(1.20)["vehicle"]["z"], 0.0)
        self.assertLess(float(traffic.crash(1.20 + 1e-6)["vehicle"]["z"]), 1e-4)
        self.assertEqual(traffic.scene(2.0, 20), traffic.scene(2.0, 20))

    def test_yaw_matches_blender_axes(self) -> None:
        fleet = traffic.scene(2.0, 120)
        for actor in fleet:
            actor_id = str(actor["id"])
            if actor_id.startswith(("cross-", "cross-far-")):
                yaw = float(actor["yaw"])
                forward_x = -math.sin(yaw)
                self.assertEqual(
                    math.copysign(1.0, forward_x),
                    math.copysign(1.0, float(actor["travel"])),
                )
            if actor_id.startswith("oncoming-"):
                self.assertLess(float(actor["travel"]), 0.0)
                self.assertAlmostEqual(float(actor["yaw"]), math.pi)

    def test_validation(self) -> None:
        for args in ((-0.1,), (6.1,), (float("nan"),)):
            with self.assertRaises(ValueError):
                traffic.scene(*args)
        with self.assertRaises(ValueError):
            traffic.scene(1.0, count=3)
        with self.assertRaises(ValueError):
            traffic.scene(1.0, delay=1.1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-log", type=Path)
    arguments, remaining = parser.parse_known_args()
    if arguments.write_log:
        report = audit()
        arguments.write_log.parent.mkdir(parents=True, exist_ok=True)
        arguments.write_log.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))
    unittest.main(argv=[sys.argv[0], *remaining])

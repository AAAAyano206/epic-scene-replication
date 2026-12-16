"""Convert the independent dynamics result into the renderer's compact schema."""

from __future__ import annotations

import json
import math
from pathlib import Path


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "physics" / "shot-087-contact.json"
OUTPUT = HERE / "trajectory.json"


def vehicle(raw: dict, crush: float, point: list[float], direction: list[float]) -> dict:
    position = raw["position_m"]
    return {
        "position": [position["x"], position["y"]],
        "yaw_deg": -math.degrees(raw["yaw_rad"]),
        "velocity_mps": [raw["velocity_mps"]["x"], raw["velocity_mps"]["y"]],
        "crush_m": crush,
        "crush_point_local": point,
        "crush_direction_local": direction,
    }


def main() -> None:
    source = json.loads(SOURCE.read_text())
    frames = []
    points = {"black": [1.25, 2.05], "yellow": [-1.18, -1.22]}
    for raw in source["frames"]:
        contact = raw["contact"]
        geometry = contact["geometry"]
        if geometry:
            points["black"] = [geometry["black_body_local_point_m"]["x"], geometry["black_body_local_point_m"]["y"]]
            points["yellow"] = [geometry["yellow_body_local_point_m"]["x"], geometry["yellow_body_local_point_m"]["y"]]
        permanent = contact["permanent_crush_m"]
        elastic = contact["elastic_crush_m"]
        black_crush = permanent["black_suv"] + 0.4 * elastic
        yellow_crush = permanent["yellow_sports_car"] + 0.6 * elastic
        black_raw = raw["vehicles"]["black_square_suv"]
        yellow_raw = raw["vehicles"]["yellow_low_sports_car"]
        gap = -contact["penetration_m"] if contact["active"] else None
        frames.append({
            "frame": raw["frame"],
            "main_timeline_frame": raw["main_timeline_frame"],
            "time_s": raw["time_s"],
            "contact": contact["active"],
            "gap_m": gap,
            "centre_distance_m": contact["centre_distance_m"],
            "contact_point": None if geometry is None else [geometry["world_point_m"]["x"], geometry["world_point_m"]["y"]],
            "normal_force_n": contact["normal_force_n"],
            "impulse_accum_ns": contact["normal_impulse_accum_ns"],
            "black": vehicle(black_raw, black_crush, points["black"], [-0.98, -0.2]),
            "yellow": vehicle(yellow_raw, yellow_crush, points["yellow"], [0.96, 0.28]),
        })
    output = {
        "schema": "contact-diagnostic-trajectory/v1",
        "source_schema": source["schema"],
        "frames": frames,
        "summary": source["summary"],
    }
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()

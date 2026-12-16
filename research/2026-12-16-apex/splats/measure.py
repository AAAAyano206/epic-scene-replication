"""Measure convex and rendered Gaussian contact envelopes."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from field import draw
import world

HERE = Path(__file__).resolve().parent
MEASURE_SCALE = 4
MEASURE_WIDTH = world.WIDTH * MEASURE_SCALE
MEASURE_HEIGHT = world.HEIGHT * MEASURE_SCALE
ALPHA_THRESHOLD = 0.12

def support_gap(frame: dict):
    geometry = frame["contact"].get("geometry")
    if geometry is None:
        return None, {}
    point = geometry["world_point_m"]
    centre = np.array((point["x"], point["y"]))
    raw = geometry["normal_black_to_yellow"]
    normal = np.array((raw["x"], raw["y"]))
    normal /= np.linalg.norm(normal)
    tangent = np.array((-normal[1], normal[0]))
    cam = world.cameras(frame, "overhead", MEASURE_WIDTH, MEASURE_HEIGHT)
    alpha = {
        name: draw(world.vehicle(name, frame), MEASURE_WIDTH, MEASURE_HEIGHT, cam)[:, :, 3]
        for name in ("black", "yellow")
    }
    samples = np.linspace(-0.55, 0.55, 1101)
    candidates = []
    # SAT reports the minimum separation axis, while its representative point
    # can sit near the middle of a long clipped face.  Scan the full local
    # side-contact span so the measured gap follows the actual closest shells.
    tangent_offsets = np.linspace(-1.10, 1.10, 45)
    sample_heights = (0.35, 0.45, 0.55, 0.65, 0.75)
    for sample_height in sample_heights:
        for tangent_offset in tangent_offsets:
            line_centre = centre + tangent_offset * tangent
            points = np.column_stack(
                (
                    line_centre[0] + samples * normal[0],
                    np.full_like(samples, -sample_height),
                    line_centre[1] + samples * normal[1],
                    np.ones_like(samples),
                )
            )
            projected = points @ cam[:12].reshape(3, 4).T
            xi = np.clip(np.rint(projected[:, 0] / projected[:, 2] * cam[12] + cam[14]).astype(int), 0, MEASURE_WIDTH - 1)
            yi = np.clip(np.rint(projected[:, 1] / projected[:, 2] * cam[13] + cam[15]).astype(int), 0, MEASURE_HEIGHT - 1)
            black = samples[alpha["black"][yi, xi] >= ALPHA_THRESHOLD]
            yellow = samples[alpha["yellow"][yi, xi] >= ALPHA_THRESHOLD]
            if len(black) and len(yellow):
                candidates.append(
                    (float(yellow.min() - black.max()), float(tangent_offset), float(black.max()), float(yellow.min()), sample_height)
                )
    if not candidates:
        return None, {"contact_band_lines_with_support": 0}
    best = min(candidates, key=lambda item: item[0])
    centre_line = min(candidates, key=lambda item: (abs(item[1]), abs(item[4] - 0.55)))
    return best[0], {
        "contact_band_tangent_range_m": [float(tangent_offsets[0]), float(tangent_offsets[-1])],
        "contact_band_lines_with_support": len(candidates),
        "minimum_gap_tangent_offset_m": best[1],
        "minimum_gap_height_m": best[4],
        "black_support_m": best[2],
        "yellow_support_m": best[3],
        "centre_line_gap_m": centre_line[0],
        "opacity_threshold": 0.12,
        "measurement_resolution": [MEASURE_WIDTH, MEASURE_HEIGHT],
    }

def main():
    rows = []
    for frame in world.FRAMES:
        gap, details = support_gap(frame)
        contact = frame["contact"]
        damage = frame.get("damage_components", {})
        rows.append({"window_index": frame["window_index"], "source_index": frame["source_index"], "time_s": frame["time_s"], "contact_active": contact["active"], "convex_signed_gap_m": -float(contact["penetration_m"]) if contact["active"] else None, "gaussian_visible_gap_m": None if gap is None else round(gap, 6), "permanent_crush_total_m": float(contact["permanent_crush_m"]["total"]), "black_damage": damage.get("black_square_suv"), "yellow_damage": damage.get("yellow_low_sports_car"), **details})
    active = [row for row in rows if row["contact_active"]]
    gaps = [row["gaussian_visible_gap_m"] for row in active if row["gaussian_visible_gap_m"] is not None]
    if not gaps:
        raise RuntimeError("no Gaussian gap measurement")
    black_damage = [row["black_damage"] for row in rows if row["black_damage"]]
    yellow_damage = [row["yellow_damage"] for row in rows if row["yellow_damage"]]
    summary = {
        "active_samples": len(active), "visible_gap_samples": len(gaps), "first_contact_visible_gap_m": gaps[0], "visible_gap_range_m": [min(gaps), max(gaps)],
        "maximum_convex_penetration_m": max(-row["convex_signed_gap_m"] for row in active), "maximum_permanent_crush_m": max(row["permanent_crush_total_m"] for row in rows),
        "maximum_black_panel_indentation_m": max(float(row["permanent_indentation_max_m"]) for row in black_damage),
        "maximum_yellow_panel_indentation_m": max(float(row["permanent_indentation_max_m"]) for row in yellow_damage),
        "first_black_trim_detached_source_index": next((row["source_index"] for row in rows if row["black_damage"] and row["black_damage"]["detached"]), None),
        "first_yellow_trim_detached_source_index": next((row["source_index"] for row in rows if row["yellow_damage"] and row["yellow_damage"]["detached"]), None),
        "calibration": world.assets()[1],
    }
    (HERE / "measurement.json").write_text(json.dumps({"summary": summary, "frames": rows}, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(summary, ensure_ascii=False))

if __name__ == "__main__":
    main()

"""Build isolated RSI G1 conditions from the Keelson photographic guide.

The output video always contains generated photographic pixels from the parent
guide.  Geometry and reduced-order state are used only to construct masks.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(1)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PARENT = ROOT / "research/2026-12-22-keelson"
DEFAULT_OUT = ROOT / ".runtime/rsi-controls"
FRAMES = 96
PADDED_FRAMES = 107
MASK_SHAPE = (256, 448)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def gaussian(canvas: np.ndarray, point: np.ndarray, radii: tuple[float, float], weight: float) -> None:
    """Maximum-composite a soft ellipse into a 256 x 448 condition map."""
    x, y = point
    if not (np.isfinite(x) and np.isfinite(y)) or x < 1 or y < 1:
        return
    rx, ry = radii
    radius = int(np.ceil(3 * max(rx, ry)))
    x0, x1 = max(0, int(x) - radius), min(canvas.shape[1], int(x) + radius + 1)
    y0, y1 = max(0, int(y) - radius), min(canvas.shape[0], int(y) + radius + 1)
    yy, xx = np.ogrid[y0:y1, x0:x1]
    field = weight * np.exp(-0.5 * (((xx - x) / rx) ** 2 + ((yy - y) / ry) ** 2))
    np.maximum(canvas[y0:y1, x0:x1], field, out=canvas[y0:y1, x0:x1])


def load_landmarks() -> tuple[list[str], np.ndarray, np.ndarray]:
    names = ["plate", "lamp", "hub", "front", "sill", "lock", "blue", "yellow"]
    marks = np.loadtxt(PARENT / "inputs/marks.csv", delimiter=",", skiprows=1)
    phase = np.genfromtxt(PARENT / "evidence/phase.csv", delimiter=",", names=True)
    guide_frame = phase["light_guide_index"][:FRAMES].astype(float)
    return names, marks, guide_frame


def point(names: list[str], marks: np.ndarray, name: str, frame: float) -> np.ndarray:
    column = 1 + 2 * names.index(name)
    return np.array(
        [np.interp(frame, marks[:, 0], marks[:, column + offset]) for offset in (0, 1)],
        dtype=np.float32,
    ) + np.array([0.0, 24.0], dtype=np.float32)


def similarity_residual(points: np.ndarray, reference: np.ndarray) -> float:
    # A deterministic least-squares similarity is used only as a visibility
    # diagnostic.  The landmark quadrilateral itself may deform in projection.
    source_center = reference.mean(axis=0)
    target_center = points.mean(axis=0)
    source = reference - source_center
    target = points - target_center
    covariance = source.T @ target
    left, singular, right = np.linalg.svd(covariance)
    rotation = left @ right
    scale = singular.sum() / max(float(np.square(source).sum()), 1e-8)
    predicted = source @ rotation * scale + target_center
    return float(np.percentile(np.linalg.norm(predicted - points, axis=1), 90))


def rear_binding(base: dict[str, np.ndarray]) -> tuple[dict[str, np.ndarray], list[dict[str, object]]]:
    """Bind rear landmarks as one visible group without copying hidden texture."""
    names, marks, guide_frames = load_landmarks()
    identity = base["identity"].astype(np.float32) / 255.0
    records: list[dict[str, object]] = []
    for output_frame, guide_frame in enumerate(guide_frames):
        visible_names = ["plate", "lamp", "sill"]
        if guide_frame >= 31:
            visible_names.append("hub")
        points = np.stack([point(names, marks, name, guide_frame) for name in visible_names])
        template = np.stack([point(names, marks, name, 55.0) for name in visible_names])
        residual = similarity_residual(points, template)
        visible = np.isfinite(residual) and residual <= 35.0 and 30 <= guide_frame <= 75
        group = np.zeros(MASK_SHAPE, np.float32)
        if visible:
            center = points.mean(axis=0)
            spread = np.ptp(points, axis=0)
            gaussian(group, center, (max(30.0, spread[0] * 0.72), max(18.0, spread[1] * 0.80)), 0.98)
            for landmark in points:
                gaussian(group, landmark, (18.0, 13.0), 1.0)
            identity[output_frame] = np.maximum(identity[output_frame], group)
        records.append(
            {
                "frame": output_frame,
                "guide_frame": round(float(guide_frame), 3),
                "visible": bool(visible),
                "landmarks": visible_names,
                "similarity_residual_px": None if not np.isfinite(residual) else round(residual, 4),
            }
        )
    result = {name: value.copy() for name, value in base.items()}
    result["identity"] = np.clip(identity * 255 + 0.5, 0, 255).astype(np.uint8)
    return result, records


def solve_load_feedback(
    hold: np.ndarray, state: np.ndarray, feedback: bool
) -> dict[str, np.ndarray]:
    """Implicit bounded reduced-order landing response at the native 120 Hz."""
    count = len(hold)
    result = {
        name: np.zeros(count, np.float64)
        for name in (
            "load", "effective_gap", "settlement", "crush_relief", "roll",
            "feedback_support", "residual", "iterations",
        )
    }
    peak_support = max(float(hold["support_z_m"].max()), 1e-6)
    last_gap = float(hold["roof_gap_m"][0])
    settlement = settlement_velocity = 0.0
    roll = roll_velocity = 0.0
    crush_relief = 0.0
    load = 0.0
    dt = 1.0 / 120.0
    for tick in range(count):
        previous = max(0, tick - 1)
        base_gap = float(hold["roof_gap_m"][tick])
        support = float(hold["support_z_m"][tick] / peak_support)
        physical_crush_rate = max(
            0.0,
            float(state["roof_deformation_m"][tick] - state["roof_deformation_m"][previous]) / dt,
        )
        guess = load
        residual = 0.0
        iterations = 1
        for iterations in range(1, 25):
            if feedback:
                next_settlement_velocity = settlement_velocity + (
                    0.11 * guess - 11.0 * settlement - 3.8 * settlement_velocity
                ) * dt
                next_settlement = np.clip(settlement + next_settlement_velocity * dt, 0.0, 0.012)
                next_roll_velocity = roll_velocity + (
                    0.50 * guess - 14.0 * roll - 4.0 * roll_velocity
                ) * dt
                next_roll = np.clip(roll + next_roll_velocity * dt, 0.0, 0.060)
                next_crush_relief = np.clip(
                    crush_relief + (0.025 * guess - 5.0 * crush_relief) * dt,
                    0.0,
                    0.008,
                )
            else:
                next_settlement_velocity = next_settlement = 0.0
                next_roll_velocity = next_roll = 0.0
                next_crush_relief = 0.0
            # Roof crush and roll relieve local penetration; rigid-body settling
            # closes the gap.  The result feeds the reaction estimate in the
            # same physical step and, through stored state, all later steps.
            unconstrained_gap = base_gap + next_crush_relief + 0.05 * next_roll - next_settlement
            feedback_support = max(0.0, 0.0015 - unconstrained_gap) if feedback else 0.0
            effective_gap = unconstrained_gap + feedback_support
            closure_speed = max(0.0, (last_gap - effective_gap) / dt)
            proximity = np.clip((0.018 - effective_gap) / 0.018, 0.0, 1.0)
            target = np.clip(
                proximity * (0.40 + 0.22 * np.clip(closure_speed / 0.45, 0.0, 1.0))
                + 0.30 * support
                + 0.15 * np.clip(physical_crush_rate / 0.8, 0.0, 1.0)
                + 0.42 * np.clip(feedback_support / 0.008, 0.0, 1.0),
                0.0,
                1.0,
            )
            candidate = 0.52 * guess + 0.48 * float(target)
            residual = abs(candidate - guess)
            guess = candidate
            if residual < 1e-5:
                break
        load = guess
        settlement_velocity, settlement = float(next_settlement_velocity), float(next_settlement)
        roll_velocity, roll = float(next_roll_velocity), float(next_roll)
        crush_relief = float(next_crush_relief)
        last_gap = float(effective_gap)
        for name, value in (
            ("load", load), ("effective_gap", effective_gap), ("settlement", settlement),
            ("crush_relief", crush_relief), ("roll", roll), ("residual", residual),
            ("feedback_support", feedback_support), ("iterations", iterations),
        ):
            result[name][tick] = value
    assert np.isfinite(np.stack(list(result.values()))).all()
    assert np.max(result["settlement"]) <= 0.0120001
    assert np.max(result["crush_relief"]) <= 0.0080001
    assert np.max(result["roll"]) <= 0.0600001
    assert np.min(result["effective_gap"]) >= 0.0014999
    assert np.max(result["feedback_support"]) <= 0.0120001
    assert np.max(result["residual"]) < 1e-5
    return result


def load_feedback(base: dict[str, np.ndarray]) -> tuple[dict[str, np.ndarray], list[dict[str, object]]]:
    """Build a reduced-order landing condition with two-way bounded feedback.

    Values are normalized cues.  They are deliberately not labelled as force or
    torque because the parent replay has no calibrated mass, inertia or impulse.
    """
    hold = np.genfromtxt(PARENT / "physics/hold.csv", delimiter=",", names=True)
    state = np.genfromtxt(PARENT / "physics/state.csv", delimiter=",", names=True)
    phase = np.genfromtxt(PARENT / "evidence/phase.csv", delimiter=",", names=True)
    contact = base["contact"].astype(np.float32) / 255.0
    peak_crush = max(float(state["roof_deformation_m"].max()), 1e-6)
    feedback = solve_load_feedback(hold, state, True)
    ablation = solve_load_feedback(hold, state, False)
    permanent_crush = 0.0
    records: list[dict[str, object]] = []
    for frame in range(FRAMES):
        tick = frame * 5
        raw_gap = float(hold["raw_roof_gap_m"][tick])
        crush = float(state["roof_deformation_m"][tick])
        permanent_crush = max(permanent_crush, crush / peak_crush)
        load_state = float(feedback["load"][tick])
        roll_response = float(feedback["roll"][tick])
        x = float(phase["target_x"][frame]) / 3.0
        y = float(phase["target_y"][frame]) / 3.0
        location = np.array([x - 28.0 * roll_response, y - 9.0 * permanent_crush], dtype=np.float32)
        field = np.zeros(MASK_SHAPE, np.float32)
        if frame >= 35 and load_state > 0.025:
            gaussian(field, location, (26.0 + 11.0 * load_state, 7.0 + 6.0 * permanent_crush), min(1.0, 0.25 + load_state))
            # The second lobe ties load to the roof settling direction instead
            # of using an isolated spark point.
            gaussian(field, location + np.array([8.0, -12.0]), (31.0, 12.0), 0.68 * load_state)
            contact[frame] = np.maximum(contact[frame], field)
        records.append(
            {
                "frame": frame,
                "tick": tick,
                "raw_gap_m": round(raw_gap, 7),
                "effective_gap_m": round(float(feedback["effective_gap"][tick]), 7),
                "load_index": round(load_state, 5),
                "load_no_feedback": round(float(ablation["load"][tick]), 5),
                "feedback_delta": round(load_state - float(ablation["load"][tick]), 5),
                "settlement_m": round(float(feedback["settlement"][tick]), 7),
                "crush_relief_m": round(float(feedback["crush_relief"][tick]), 7),
                "feedback_support_m": round(float(feedback["feedback_support"][tick]), 7),
                "permanent_crush_index": round(permanent_crush, 5),
                "roll_response_rad": round(roll_response, 6),
                "solver_iterations": int(feedback["iterations"][tick]),
                "solver_residual": round(float(feedback["residual"][tick]), 8),
                "target_x": round(float(location[0]), 3),
                "target_y": round(float(location[1]), 3),
            }
        )
    result = {name: value.copy() for name, value in base.items()}
    result["contact"] = np.clip(contact * 255 + 0.5, 0, 255).astype(np.uint8)
    return result, records


def damage_history(base: dict[str, np.ndarray]) -> tuple[dict[str, np.ndarray], list[dict[str, object]]]:
    """Keep side/rear damage permanent and open roof damage only at landing."""
    names, marks, guide_frames = load_landmarks()
    control = np.genfromtxt(PARENT / "physics/control.csv", delimiter=",", names=True, dtype=None, encoding="utf8")
    rear = np.genfromtxt(PARENT / "physics/rear-audit.csv", delimiter=",", names=True)
    side_max = max(float(control["side_damage_history_m"].max()), 1e-7)
    roof_max = max(float(control["roof_damage_history_m"].max()), 1e-7)
    rear_max = max(float(rear["lower_rear_deformation_m"].max()), 1e-7)
    damage = base["damage"].astype(np.float32) / 255.0
    records: list[dict[str, object]] = []
    side_memory = rear_memory = roof_memory = 0.0
    for frame, guide_frame in enumerate(guide_frames):
        tick = frame * 5
        side_memory = max(
            side_memory,
            float(control["side_damage_history_m"][: tick + 1].max()) / side_max,
        )
        rear_memory = max(
            rear_memory,
            float(rear["lower_rear_deformation_m"][: tick + 1].max()) / rear_max,
        )
        if bool(control["roof_contact_active"][tick]):
            roof_memory = max(
                roof_memory,
                float(control["roof_damage_history_m"][: tick + 1].max()) / roof_max,
            )
        field = np.zeros(MASK_SHAPE, np.float32)
        lamp = point(names, marks, "lamp", guide_frame)
        plate = point(names, marks, "plate", guide_frame)
        sill = point(names, marks, "sill", guide_frame)
        hub = point(names, marks, "hub", guide_frame)
        front = point(names, marks, "front", guide_frame)
        if guide_frame >= 34 and side_memory > 0:
            gaussian(field, 0.50 * hub + 0.50 * front + np.array([0.0, 20.0]), (31.0, 12.0), 0.92 * side_memory)
        if guide_frame >= 34 and rear_memory > 0:
            gaussian(field, 0.55 * lamp + 0.45 * plate, (27.0, 17.0), 0.86 * rear_memory)
        if guide_frame >= 45 and roof_memory > 0:
            gaussian(field, sill + np.array([29.0, -13.0]), (27.0, 9.0), 0.84 * roof_memory)
        damage[frame] = np.maximum(damage[frame], field)
        records.append(
            {
                "frame": frame,
                "tick": tick,
                "guide_frame": round(float(guide_frame), 3),
                "side_memory": round(side_memory, 5),
                "rear_memory": round(rear_memory, 5),
                "roof_memory": round(roof_memory, 5),
                "new_side_load": bool(72 <= tick <= 80),
                "new_rear_load": bool(72 <= tick <= 81),
                "new_roof_load": bool(control["roof_contact_active"][tick] and tick <= 233),
            }
        )
    result = {name: value.copy() for name, value in base.items()}
    result["damage"] = np.clip(damage * 255 + 0.5, 0, 255).astype(np.uint8)
    return result, records


def copy_clip(output: Path) -> None:
    source = PARENT / "inputs/held.mp4"
    shutil.copyfile(source, output)
    probe = json.loads(
        subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                "stream=width,height,nb_frames,r_frame_rate", "-of", "json", str(output),
            ]
        )
    )["streams"][0]
    assert (int(probe["width"]), int(probe["height"]), int(probe["nb_frames"])) == (1344, 624, FRAMES)


def write_maps(path: Path, maps: dict[str, np.ndarray]) -> None:
    for name in ("identity", "contact", "damage"):
        assert maps[name].shape == (PADDED_FRAMES, *MASK_SHAPE)
        assert maps[name].dtype == np.uint8
        maps[name][FRAMES:] = maps[name][FRAMES - 1]
    np.savez_compressed(path, **maps)


def merge_records(groups: list[tuple[str, list[dict[str, object]]]]) -> list[dict[str, object]]:
    assert groups and all(len(rows) == FRAMES for _, rows in groups)
    merged: list[dict[str, object]] = []
    for frame in range(FRAMES):
        row: dict[str, object] = {"frame": frame}
        for prefix, records in groups:
            for key, value in records[frame].items():
                if key != "frame":
                    row[f"{prefix}_{key}"] = value
        merged.append(row)
    return merged


def write_records(path: Path, rows: list[dict[str, object]]) -> None:
    fields: list[str] = []
    for row in rows:
        for field in row:
            if field not in fields:
                fields.append(field)
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build_variant(variant: str, output_root: Path) -> None:
    destination = output_root / variant
    destination.mkdir(parents=True, exist_ok=True)
    with np.load(PARENT / "inputs/gates.npz", allow_pickle=False) as archive:
        base = {name: archive[name].copy() for name in ("identity", "contact", "damage")}
    if variant == "rear":
        maps, frames = rear_binding(base)
        changed = "identity"
        controls = "plate, lamp, rear sill and visible rear hub as one projected group"
        limitations = "The landmarks are digitized Light-guide coordinates. This is a robust projected binding mask, not a solved 3D body pose."
    elif variant == "load":
        maps, frames = load_feedback(base)
        changed = "contact"
        controls = "roof gap, closure, support correction, crush history and bounded roll response"
        limitations = "Load and roll are normalized reduced-order controls. They are not calibrated force, torque or a newly solved rigid-body trajectory."
    elif variant == "damage":
        maps, frames = damage_history(base)
        changed = "damage"
        controls = "separate permanent side, lower-rear and roof-contact damage histories"
        limitations = "Damage zones inherit digitized Light landmarks. They constrain generation but do not prove material strain."
    elif variant == "combined":
        rear_maps, rear_rows = rear_binding(base)
        load_maps, load_rows = load_feedback(rear_maps)
        maps, damage_rows = damage_history(load_maps)
        frames = merge_records([("rear", rear_rows), ("load", load_rows), ("damage", damage_rows)])
        changed = "identity, contact, damage"
        controls = "rear group binding plus reduced-order landing feedback plus separated permanent damage"
        limitations = "Combined only for follow-up after the three isolated changes are reviewed. All limitations of the component controls apply."
    else:
        raise AssertionError(variant)
    copy_clip(destination / "clip.mp4")
    write_maps(destination / "gates.npz", maps)
    write_records(destination / "control.csv", frames)
    manifest = {
        "schema": "rsi-g1-condition-v1",
        "variant": variant,
        "parent": "keelson-coherent",
        "clip": {"path": "clip.mp4", "sha256": sha256(destination / "clip.mp4"), "pixels": "parent photographic guide"},
        "gates": {"path": "gates.npz", "sha256": sha256(destination / "gates.npz"), "shape": [PADDED_FRAMES, *MASK_SHAPE]},
        "changed_channel": changed,
        "controls": controls,
        "limitations": limitations,
    }
    (destination / "control.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(destination)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", choices=("rear", "load", "damage", "combined"), required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    build_variant(arguments.variant, arguments.output)

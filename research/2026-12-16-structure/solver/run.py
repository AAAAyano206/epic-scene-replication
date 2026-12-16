#!/usr/bin/env python3
"""Run nominal, severe and convergence cases and export render bindings."""

from __future__ import annotations

import argparse
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import time
import subprocess

import numpy as np

from model import build_vehicle
from solve import SolverConfig, SolverResult, critical_time_step, solve


HERE = Path(__file__).resolve().parent
OUTPUTS = HERE / "outputs"
ASSET_AXIS = "asset +X right, +Y front, +Z up"


def _asset_coordinates(value: np.ndarray) -> np.ndarray:
    """Map solver +X forward/+Y up/+Z left to the canonical asset axes."""
    return np.stack((-value[..., 2], value[..., 0], value[..., 1]), axis=-1)


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _rigid_removed_residual(reference: np.ndarray, deformed: np.ndarray, mass: np.ndarray) -> np.ndarray:
    """Return final deformation after removing best-fit translation/rotation."""
    weights = mass / mass.sum()
    reference_centre = np.sum(reference * weights[:, None], axis=0)
    deformed_centre = np.sum(deformed * weights[:, None], axis=0)
    a = reference - reference_centre
    b = deformed - deformed_centre
    covariance = (b * weights[:, None]).T @ a
    u, _, vt = np.linalg.svd(covariance)
    rotation = u @ vt
    if np.linalg.det(rotation) < 0:
        u[:, -1] *= -1
        rotation = u @ vt
    aligned = b @ rotation + reference_centre
    return aligned - reference


def _rigid_transforms(reference: np.ndarray, positions: np.ndarray, mass: np.ndarray) -> np.ndarray:
    """Return column-vector homogeneous transforms from rest to each frame."""
    weights = mass / mass.sum()
    reference_centre = np.sum(reference * weights[:, None], axis=0)
    centred_reference = reference - reference_centre
    matrices = np.empty((len(positions), 4, 4), np.float64)
    for frame, value in enumerate(positions):
        centre = np.sum(value * weights[:, None], axis=0)
        centred = value - centre
        covariance = centred_reference.T @ (centred * weights[:, None])
        u, _, vt = np.linalg.svd(covariance)
        column_rotation = vt.T @ u.T
        if np.linalg.det(column_rotation) < 0:
            vt[-1, :] *= -1
            column_rotation = vt.T @ u.T
        translation = centre - column_rotation @ reference_centre
        matrices[frame] = np.eye(4)
        matrices[frame, :3, :3] = column_rotation
        matrices[frame, :3, 3] = translation
    return matrices


def _roll_degrees(matrices: np.ndarray) -> np.ndarray:
    """Extract continuous asset-Y rollover from the fitted body transform."""
    value = np.degrees(np.arctan2(-matrices[:, 0, 2], matrices[:, 2, 2]))
    return np.degrees(np.unwrap(np.radians(value)))


def _frame_sample(result: SolverResult, fps: int = 24, frames: int = 144) -> np.ndarray:
    target = np.arange(frames, dtype=np.float64) / fps
    indices = np.searchsorted(result.times, target, side="left")
    indices = np.clip(indices, 0, len(result.times) - 1)
    previous = np.maximum(indices - 1, 0)
    choose_previous = np.abs(result.times[previous] - target) < np.abs(result.times[indices] - target)
    indices[choose_previous] = previous[choose_previous]
    return indices


def _summary(name: str, config: SolverConfig, model, result: SolverResult, elapsed: float) -> dict:
    initial = result.positions[0]
    final = result.positions[-1]
    residual = _rigid_removed_residual(initial, final, model.mass)
    broken = np.flatnonzero(~result.active[-1])
    member_length = np.linalg.norm(final[model.members[:, 1]] - final[model.members[:, 0]], axis=1)
    permanent_length_change = member_length - result.rest_lengths
    peak_contact_sample = np.unravel_index(np.argmax(result.contact_force), result.contact_force.shape)
    peak_member_sample = np.unravel_index(np.argmax(np.abs(result.member_force)), result.member_force.shape)
    body_matrices = _rigid_transforms(_asset_coordinates(model.nodes), _asset_coordinates(result.positions), model.mass)
    roll = _roll_degrees(body_matrices)
    roof_down_error = np.degrees(np.arccos(np.clip(-body_matrices[:, 2, 2], -1.0, 1.0)))
    return {
        "case": name,
        "classification": "corotational axial-truss structural submodel with bilinear elastoplastic return mapping, member deletion and penalty contact",
        "configuration": asdict(config),
        "elapsed_seconds": round(elapsed, 4),
        "nodes": len(model.nodes),
        "members": len(model.members),
        "critical_linear_time_step_seconds": critical_time_step(model),
        "time_step_to_critical_ratio": config.time_step / critical_time_step(model),
        "output_samples": len(result.times),
        "peak_contact_force_newtons": float(result.contact_force[peak_contact_sample]),
        "peak_contact_time_seconds": float(result.times[peak_contact_sample[0]]),
        "peak_member_force_newtons": float(abs(result.member_force[peak_member_sample])),
        "peak_member_force_time_seconds": float(result.times[peak_member_sample[0]]),
        "ground_impulse_newton_seconds": _asset_coordinates(result.contact_impulse[-1]).tolist(),
        "peak_absolute_plastic_strain": float(np.max(np.abs(result.plastic_strain[-1]))),
        "members_yielded": int(np.count_nonzero(np.abs(result.plastic_strain[-1]) > 1.0e-8)),
        "members_fractured": [
            {"member": int(member), "group": model.member_groups[member], "nodes": model.members[member].tolist()}
            for member in broken
        ],
        "maximum_residual_node_displacement_m": float(np.linalg.norm(residual, axis=1).max()),
        "maximum_permanent_member_length_change_m": float(np.abs(permanent_length_change).max()),
        "initial_total_energy_joules": float(result.energy[0, -1]),
        "final_total_energy_joules": float(result.energy[-1, -1]),
        "plastic_work_joules": float(result.energy[-1, 3]),
        "energy_reduction_fraction": float(1.0 - result.energy[-1, -1] / result.energy[0, -1]),
        "contact_sequence": {
            group: {
                "first_time_seconds": float(result.times[np.flatnonzero(np.any(result.contact_force[:, mask] > 100.0, axis=1))[0]]),
                "peak_force_newtons": float(result.contact_force[:, mask].max()),
            }
            for group, mask in {
                "floor": np.asarray(["-floor-" in label for label in model.labels]),
                "belt": np.asarray(["-belt-" in label for label in model.labels]),
                "roof": np.asarray(["-roof-" in label for label in model.labels]),
            }.items()
            if np.any(result.contact_force[:, mask] > 100.0)
        },
        "events": result.events,
        "gross_roll_degrees": {
            "initial": float(roll[0]),
            "maximum": float(roll.max()),
            "final": float(roll[-1]),
        },
        "final_roof_normal_error_from_down_degrees": float(roof_down_error[-1]),
        "final_centre_of_mass_speed_metres_per_second": float(np.linalg.norm(np.average(result.velocities[-1], axis=0, weights=model.mass))),
    }


def _export(name: str, config: SolverConfig, model, result: SolverResult, elapsed: float) -> dict:
    indices = _frame_sample(result)
    rest_asset = _asset_coordinates(model.nodes).astype(np.float32)
    xyz_asset = _asset_coordinates(result.positions[indices]).astype(np.float32)
    body_matrix = _rigid_transforms(rest_asset, xyz_asset, model.mass).astype(np.float32)
    wheel_centres = np.asarray(((-0.82, -1.58, -0.45), (0.82, -1.58, -0.45), (-0.82, 1.58, -0.45), (0.82, 1.58, -0.45)), np.float32)
    path = OUTPUTS / f"{name}.npz"
    np.savez_compressed(
        path,
        structure_nodes_rest=rest_asset,
        structure_nodes_xyz=xyz_asset,
        structure_nodes_velocity=_asset_coordinates(result.velocities[indices]).astype(np.float32),
        structure_members=model.members.astype(np.int32),
        structure_member_active=result.active[indices],
        structure_member_plastic_strain=result.plastic_strain[indices].astype(np.float32),
        structure_member_force=result.member_force[indices].astype(np.float32),
        structure_member_rest_length=result.rest_lengths.astype(np.float32),
        structure_contact_force=result.contact_force[indices].astype(np.float32),
        structure_contact_impulse=_asset_coordinates(result.contact_impulse[indices]).astype(np.float32),
        frame_time=(np.arange(144, dtype=np.float32) / 24.0),
        structure_body_matrix=body_matrix,
        wheel_matrix=np.repeat(body_matrix[:, None, :, :], 4, axis=1),
        wheel_centres_rest=wheel_centres,
        wheel_matrix_role=np.asarray("rigid body attachment only; tyre deformation, suspension travel and wheel spin require a separate wheel solver"),
        member_area=model.areas.astype(np.float32),
        member_yield_stress=model.yield_stress.astype(np.float32),
        member_fracture_plastic_strain=model.fracture_strain.astype(np.float32),
        member_group=np.asarray(model.member_groups),
        node_label=np.asarray(model.labels),
        axis=np.asarray(ASSET_AXIS),
    )
    summary = _summary(name, config, model, result, elapsed)
    summary["npz"] = str(path.relative_to(HERE))
    summary["npz_sha256"] = _sha256(path)
    (OUTPUTS / f"{name}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration", type=float, default=6.0)
    parser.add_argument("--time-step", type=float, default=0.000125)
    parser.add_argument("--input", type=Path, default=HERE.parent.parent / "2026-12-16-impact" / "outputs" / "pin.mp4")
    args = parser.parse_args()
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    model = build_vehicle()
    base = SolverConfig(duration=args.duration, time_step=args.time_step, output_fps=240.0)
    cases = {
        "nominal": base,
        "severe": replace(base, name="severe", vertical_velocity=-11.0, forward_velocity=-15.0, roll_rate=9.0),
        "nominal-half-step": replace(base, name="nominal-half-step", time_step=args.time_step / 2),
        "rollover": replace(base, name="rollover", initial_roll_degrees=75.0, roll_rate=6.2, friction=0.22, vertical_velocity=-5.0, forward_velocity=12.0),
        "rollover-half-step": replace(base, name="rollover-half-step", initial_roll_degrees=75.0, roll_rate=6.2, friction=0.22, vertical_velocity=-5.0, forward_velocity=12.0, time_step=args.time_step / 2),
    }
    summaries = {}
    for name, config in cases.items():
        started = time.perf_counter()
        result = solve(model, config)
        summaries[name] = _export(name, config, model, result, time.perf_counter() - started)
        print(name, summaries[name]["peak_contact_force_newtons"], summaries[name]["members_yielded"], len(summaries[name]["members_fractured"]))

    nominal, refined = summaries["nominal"], summaries["nominal-half-step"]
    convergence = {
        "peak_contact_relative_difference": abs(nominal["peak_contact_force_newtons"] - refined["peak_contact_force_newtons"]) / refined["peak_contact_force_newtons"],
        "plastic_strain_absolute_difference": abs(nominal["peak_absolute_plastic_strain"] - refined["peak_absolute_plastic_strain"]),
        "residual_displacement_relative_difference": abs(nominal["maximum_residual_node_displacement_m"] - refined["maximum_residual_node_displacement_m"]) / refined["maximum_residual_node_displacement_m"],
    }
    rollover, rollover_refined = summaries["rollover"], summaries["rollover-half-step"]
    rollover_convergence = {
        "terminal_roll_absolute_difference_degrees": abs(rollover["gross_roll_degrees"]["final"] - rollover_refined["gross_roll_degrees"]["final"]),
        # Asset +Z is up, so component 2 is the ground-normal impulse.
        "ground_normal_impulse_relative_difference": abs(rollover["ground_impulse_newton_seconds"][2] - rollover_refined["ground_impulse_newton_seconds"][2]) / abs(rollover_refined["ground_impulse_newton_seconds"][2]),
        "plastic_strain_absolute_difference": abs(rollover["peak_absolute_plastic_strain"] - rollover_refined["peak_absolute_plastic_strain"]),
        "terminal_speed_absolute_difference_metres_per_second": abs(rollover["final_centre_of_mass_speed_metres_per_second"] - rollover_refined["final_centre_of_mass_speed_metres_per_second"]),
    }
    if not 175.0 <= rollover["gross_roll_degrees"]["final"] <= 190.0:
        raise RuntimeError(f"rollover terminal angle failed: {rollover['gross_roll_degrees']['final']}")
    if not all(group in rollover["contact_sequence"] for group in ("belt", "roof")):
        raise RuntimeError("rollover did not solve both side and roof contact")
    report = {
        "schema": "vehicle-structure-solver-v1",
        "axis": ASSET_AXIS,
        "frame_contract": {"fps": 24, "frames": 144, "duration_seconds": 6.0},
        "visual_timing_reference": {
            "path": str(args.input.relative_to(HERE.parents[2])),
            "sha256": _sha256(args.input),
            "probe": json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                "stream=width,height,r_frame_rate,nb_frames,duration", "-of", "json", args.input,
            ])),
            "role": "timing and shot intent only; video pixels and the prior keyed damage curves do not drive structural forces",
        },
        "cases": summaries,
        "convergence": convergence,
        "rollover_convergence": rollover_convergence,
    }
    (OUTPUTS / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()


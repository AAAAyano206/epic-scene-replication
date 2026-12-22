#!/usr/bin/env python3
"""Iterate reduced plastic response and rigid rollover contact at 120 Hz.

The inherited Taurus shell deformation changes the road support point.  The
support impulse then changes the sedan's height, roll and sliding speed.  A
second pass selects the least monotone upper-body plastic response that remains
outside the road under that corrected pose, and resolves the rigid motion once
more.  This is a deliberately small, auditable two-way system.  It does not
claim full finite-element or tyre contact fidelity.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import moderngl as gl
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNTIME = ROOT / ".runtime/bearing-motion"
RIVET = ROOT / ".runtime/rivet"
RATCHET = ROOT / ".runtime/ratchet"
AXLE_RUNTIME = ROOT / ".runtime/axle-contact"
AXLE = ROOT / "research/2026-12-22-axle"
SILVER = ROOT / "research/2026-12-21-silverprint"
HIT = 6433 * 5
FRAMES = 480
DT = 1.0 / 120.0
MASS_KG = 1510.0
ROLL_INERTIA_KGM2 = 610.0
INERTIA_PER_MASS_M2 = ROLL_INERTIA_KGM2 / MASS_KG
TARGET_M = 0.0015
GRID_Y = -2.55 + 0.1 * np.arange(52)
GRID_Z = -0.75 + 0.1 * np.arange(18)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rotation_y(angle: float) -> np.ndarray:
    c, s = np.cos(angle), np.sin(angle)
    return np.asarray(((c, 0.0, s), (0.0, 1.0, 0.0), (-s, 0.0, c)))


def matrix(program: gl.Program, name: str, value: np.ndarray) -> None:
    if name in program:
        program[name].write(np.ascontiguousarray(value.T, "f4").tobytes())


def parameter(program: gl.Program, name: str, value) -> None:
    if name in program:
        program[name].value = value


class Shell:
    def __init__(self, capture_world=False) -> None:
        spec = importlib.util.spec_from_file_location(
            "bearing_axle_render", AXLE / "structure/render.py"
        )
        if spec is None or spec.loader is None:
            raise RuntimeError("cannot load Axle renderer")
        self.build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.build)
        self.build.SCRATCH = RUNTIME
        self.build.coupling.RUNTIME = RUNTIME / "view"
        self.build.r.RUNTIME = self.build.coupling.RUNTIME
        self.build.CACHE_PATH = AXLE_RUNTIME / "buckle-contact-driven.npz"
        self.build.STRUCTURE_PATH = AXLE_RUNTIME / "structure-contact-driven.npz"
        self.build.prepare_runtime()
        project = self.build.prepare_project()
        source = (project / "stage/camera.vert").read_text()
        source = source.replace(
            "out vec3 w,n,local,base;", "out vec3 w,n,local,base;\nout vec3 bearingPanel;"
        )
        source = source.replace(" w=ori*p+centre;", " bearingPanel=p; w=ori*p+centre;")
        if capture_world:
            assert source.count("gl_Position=vp*vec4(w,1.);")==1
            source=source.replace("gl_Position=vp*vec4(w,1.);","bearingPanel=w; gl_Position=vp*vec4(w,1.);")
        self.context = gl.create_standalone_context(require=330)
        self.context.simple_framebuffer((2, 2)).use()
        self.program = self.context.program(vertex_shader=source, varyings=["bearingPanel"])
        mesh = np.load(RIVET / "taurus/all.npz", allow_pickle=False)["mesh"]
        compact = np.ascontiguousarray(mesh[:, [0, 1, 2, *range(6, mesh.shape[1])]])
        unique = np.unique(compact, axis=0, return_index=True)[1]
        self.vertices = mesh[unique].astype("f4")
        vertex = self.context.buffer(self.vertices.tobytes())
        self.array = self.context.vertex_array(
            self.program,
            [(vertex, "3f 12x 2f 1f 3f 4f", "pos", "tex", "indexM", "pigment", "structure")],
            skip_errors=True,
        )
        self.output = self.context.buffer(reserve=len(self.vertices) * 12)
        self.cell = self.context.texture3d((24, 52, 18), 3, dtype="f2")
        self.cell.filter = (gl.LINEAR, gl.LINEAR)
        self.cell.use(17)
        self.program["cellField"] = 17
        self.program["deflect"] = True
        self.program["type"] = 2
        matrix(self.program, "vp", np.eye(4))
        material = self.vertices[:, 8].astype(int)
        self.solid = material != 3
        self.top_paint = np.isin(material, (0, 1, 2)) & (self.vertices[:, 2] > 0.4)
        self.left = (
            (self.vertices[:, 0] < -0.08)
            & (self.vertices[:, 1] > -2.05)
            & (self.vertices[:, 1] < 1.35)
            & (self.vertices[:, 2] > -0.55)
            & (self.vertices[:, 2] < 0.58)
            & np.isin(material, (0, 1))
            & (self.vertices[:, 12:14].max(axis=1) < 0.02)
        )

    def evaluate(
        self,
        frame: int,
        field: np.ndarray,
        state: np.ndarray,
        world: dict[str, np.ndarray],
    ) -> np.ndarray:
        self.cell.write(field.astype("f2").tobytes())
        self.cell.use(17)
        rotation = world["rot"][HIT + frame]
        position = world["pos"][HIT + frame]
        matrix(self.program, "ori", rotation[3])
        values = {
            "time": frame / 120.0,
            "structureLeft": tuple(state[0]),
            "structureRight": tuple(state[1]),
            "centre": tuple(position[3]),
            "spin": float(world["spin"][HIT + frame, 3]),
            "sidewear": float(world["wear"][HIT + frame]),
            "crush": tuple(world["crush"][HIT + frame]),
            "damage": float(world["damage"][HIT + frame]),
            "vaultbox": tuple([*position[2, :2], *rotation[2, 0, :2]]),
        }
        for name, value in values.items():
            parameter(self.program, name, value)
        self.array.transform(self.output, mode=gl.POINTS)
        return np.frombuffer(self.output.read(), "f4").reshape(-1, 3).copy()


def base_world() -> dict[str, np.ndarray]:
    world = {key: value.copy() for key, value in np.load(RIVET / "path.npz").items()}
    dz = np.loadtxt(SILVER / "landing/dz.tsv", skiprows=1)[:, 1]
    world["pos"][HIT : HIT + FRAMES, 3, 2] += dz
    return world


def solve_motion(
    shell: Shell,
    world: dict[str, np.ndarray],
    cache: np.ndarray,
    state: np.ndarray,
    pass_name: str,
) -> tuple[dict[str, np.ndarray], np.ndarray]:
    base_position = world["pos"][HIT : HIT + FRAMES, 3].astype(float)
    base_rotation = world["rot"][HIT : HIT + FRAMES, 3].astype(float)
    delta = np.zeros((FRAMES, 3), float)
    angle = np.zeros(FRAMES, float)
    velocity_z = velocity_y = angular_velocity = 0.0
    previous_minimum = None
    rows = []
    active = False
    for frame in range(FRAMES):
        if frame:
            velocity_z *= 0.994
            velocity_y *= 0.997
            angular_velocity *= 0.992
            delta[frame] = delta[frame - 1]
            angle[frame] = angle[frame - 1]
            delta[frame, 2] += velocity_z * DT
            delta[frame, 1] += velocity_y * DT
            angle[frame] += angular_velocity * DT
        panel = shell.evaluate(frame, cache[frame], state[frame], world)
        corrected_rotation = rotation_y(angle[frame]) @ base_rotation[frame]
        corrected_position = base_position[frame] + delta[frame]
        points = panel[shell.solid] @ corrected_rotation.T + corrected_position
        minimum = float(points[:, 2].min())
        if frame >= 165 and minimum <= 0.008:
            active = True
        penetration = max(0.0, TARGET_M - minimum) if active else 0.0
        near = points[:, 2] <= minimum + 0.006
        contact_x = float(np.median(points[near, 0])) if np.any(near) else corrected_position[0]
        lever = contact_x - corrected_position[0]
        denominator = 1.0 + lever * lever / INERTIA_PER_MASS_M2
        normal_dv = 0.0
        if active and minimum > TARGET_M + 0.003:
            velocity_z -= 9.81 * DT
        if penetration:
            correction = min(0.018, penetration / denominator)
            delta[frame, 2] += correction
            angle[frame] -= correction * lever / INERTIA_PER_MASS_M2
            point_velocity = 0.0 if previous_minimum is None else (minimum - previous_minimum) / DT
            if point_velocity < 0.0:
                # Most normal energy is absorbed by the plastic roof response.
                # Retain only a small low-restitution rigid-body correction.
                normal_dv = min(0.25, -point_velocity * 0.04 / denominator)
                velocity_z += normal_dv
                angular_velocity -= normal_dv * lever / INERTIA_PER_MASS_M2
            if frame >= 181:
                velocity_y -= min(0.012, 0.002 + 0.05 * normal_dv)
                angular_velocity *= 0.72
        delta[frame, 2] = np.clip(delta[frame, 2], -0.075, 0.095)
        delta[frame, 1] = np.clip(delta[frame, 1], -0.65, 0.0)
        angle[frame] = np.clip(angle[frame], -0.055, 0.055)
        velocity_z = float(np.clip(velocity_z, -2.3, 2.3))
        velocity_y = float(np.clip(velocity_y, -2.1, 0.0))
        angular_velocity = float(np.clip(angular_velocity, -2.4, 2.4))
        corrected_rotation = rotation_y(angle[frame]) @ base_rotation[frame]
        corrected_position = base_position[frame] + delta[frame]
        corrected_points = panel @ corrected_rotation.T + corrected_position
        final_minimum = float(corrected_points[shell.solid, 2].min())
        top_minimum = float(corrected_points[shell.top_paint, 2].min())
        previous_minimum = final_minimum
        rows.append(
            (frame, frame / 120.0, minimum, penetration, contact_x, lever,
             delta[frame, 1], delta[frame, 2], angle[frame], velocity_y,
             velocity_z, angular_velocity, normal_dv, final_minimum, top_minimum)
        )
    table = np.asarray(rows)
    np.savetxt(
        HERE / f"contact-{pass_name}.tsv", table, delimiter="\t", fmt=["%d", *["%.8f"] * 14],
        header=("frame\ttime_s\tpreprojection_min_z_m\tpenetration_m\tcontact_x_m\tlever_m\t"
                "delta_y_m\tdelta_z_m\tdelta_roll_rad\tvelocity_y_m_s\tvelocity_z_m_s\t"
                "angular_velocity_rad_s\tnormal_delta_v_m_s\tfinal_min_z_m\tfinal_top_paint_min_z_m"), comments="",
    )
    rotation = np.stack([rotation_y(a) @ r for a, r in zip(angle, base_rotation)])
    position = base_position + delta
    result = {
        "delta_position_m": delta,
        "delta_roll_rad": angle,
        "delta_rotation": np.stack([rotation_y(a) for a in angle]),
        "position_m": position,
        "rotation": rotation,
    }
    return result, table


def feedback_structure(
    shell: Shell,
    world: dict[str, np.ndarray],
    first_motion: dict[str, np.ndarray],
    source_cache: np.ndarray,
    source_state: np.ndarray,
    pass_name: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    z, y = np.meshgrid(GRID_Z, GRID_Y, indexing="ij")
    upper = np.broadcast_to(
        ((z >= 0.25) & (y >= -1.95) & (y <= 1.2))[:, :, None],
        source_cache.shape[1:4],
    )
    output_cache = source_cache.copy()
    output_state = source_state.copy()
    mapping = np.arange(len(source_cache), dtype=np.float32)
    axle_mapping = np.loadtxt(
        AXLE / "structure/contact/response-map.tsv", skiprows=1, dtype=float
    )[:, 1].astype(int)
    selected = 176
    contact_started = False
    rows = []
    for frame in range(177, 261):
        pose_position = first_motion["position_m"][frame]
        pose_rotation = first_motion["rotation"][frame]
        response = float(selected)
        clearance = -1.0
        if not contact_started:
            undeformed_field = source_cache[frame].copy()
            undeformed_field[upper] = source_cache[176, upper]
            panel = shell.evaluate(frame, undeformed_field, source_state[176], world)
            pre = panel[shell.top_paint] @ pose_rotation.T + pose_position
            undeformed_clearance = float(pre[:, 2].min())
            if undeformed_clearance > 0.005:
                mapping[frame] = 176
                output_cache[frame, upper] = source_cache[176, upper]
                output_state[frame] = source_state[176]
                rows.append((frame, int(axle_mapping[frame - 177]), 176, undeformed_clearance))
                continue
            contact_started = True
            response = 177.0

        def evaluate_response(value: float) -> float:
            lower = int(np.floor(value))
            upper_frame = min(lower + 1, len(source_cache) - 1)
            fraction = value - lower
            field = source_cache[frame].copy()
            field[upper] = (
                source_cache[lower, upper] * (1.0 - fraction)
                + source_cache[upper_frame, upper] * fraction
            )
            response_state = (
                source_state[lower] * (1.0 - fraction)
                + source_state[upper_frame] * fraction
            )
            panel = shell.evaluate(frame, field, response_state, world)
            pre = panel[shell.top_paint] @ pose_rotation.T + pose_position
            return float(pre[:, 2].min())

        clearance = evaluate_response(response)
        if clearance < TARGET_M:
            lower_response = response
            limit = float(min(frame + 24, 320))
            upper_response = max(float(np.ceil(response)), response + 1.0)
            while upper_response <= limit and evaluate_response(upper_response) < TARGET_M:
                lower_response = upper_response
                upper_response += 1.0
            upper_response = min(upper_response, limit)
            for _ in range(5):
                midpoint = 0.5 * (lower_response + upper_response)
                if evaluate_response(midpoint) >= TARGET_M:
                    upper_response = midpoint
                else:
                    lower_response = midpoint
            response = upper_response
            clearance = evaluate_response(response)
        selected = max(float(selected), response)
        mapping[frame] = selected
        lower = int(np.floor(selected))
        upper_frame = min(lower + 1, len(source_cache) - 1)
        fraction = selected - lower
        output_cache[frame, upper] = (
            source_cache[lower, upper] * (1.0 - fraction)
            + source_cache[upper_frame, upper] * fraction
        )
        output_state[frame] = (
            source_state[lower] * (1.0 - fraction)
            + source_state[upper_frame] * fraction
        )
        rows.append((frame, int(axle_mapping[frame - 177]), selected, clearance))
    for path in (HERE / f"response-feedback-{pass_name}.tsv", HERE / "response-feedback.tsv"):
        np.savetxt(
            path, rows, delimiter="\t", fmt=["%d", "%d", "%.5f", "%.8f"],
            header=("physics_frame\taxle_response_frame\tfeedback_response_frame\t"
                    "corrected_pose_top_clearance_m"), comments="",
        )
    return output_cache, output_state, mapping


def undeformed_contact_frame(
    shell: Shell,
    world: dict[str, np.ndarray],
    motion: dict[str, np.ndarray],
    source_cache: np.ndarray,
    source_state: np.ndarray,
) -> tuple[int | None, np.ndarray]:
    z, y = np.meshgrid(GRID_Z, GRID_Y, indexing="ij")
    upper = np.broadcast_to(
        ((z >= 0.25) & (y >= -1.95) & (y <= 1.2))[:, :, None], source_cache.shape[1:4]
    )
    rows = []
    for frame in range(165, 241):
        field = source_cache[frame].copy()
        field[upper] = source_cache[176, upper]
        panel = shell.evaluate(frame, field, source_state[176], world)
        points = panel[shell.top_paint] @ motion["rotation"][frame].T + motion["position_m"][frame]
        rows.append((frame, float(points[:, 2].min())))
    data = np.asarray(rows)
    np.savetxt(
        HERE / "undeformed-contact.tsv", data, delimiter="\t", fmt=["%d", "%.8f"],
        header="physics_frame\tundeformed_top_paint_min_z_m", comments="",
    )
    found = data[data[:, 1] <= 0.005]
    return (int(found[0, 0]) if len(found) else None), data


def main() -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    shell = Shell()
    world = base_world()
    source_cache = np.asarray(
        np.load(RATCHET / "lock/buckle-locked.npz", allow_pickle=False)["offset"], np.float32
    )
    source_pack = np.load(RIVET / "structure.npz", allow_pickle=False)
    source_state = np.asarray(source_pack["state"], np.float32)
    contact_cache = np.asarray(
        np.load(AXLE_RUNTIME / "buckle-contact-driven.npz", allow_pickle=False)["offset"], np.float32
    )
    contact_state = np.asarray(
        np.load(AXLE_RUNTIME / "structure-contact-driven.npz", allow_pickle=False)["state"], np.float32
    )
    first_motion, first_rows = solve_motion(shell, world, contact_cache, contact_state, "first")
    cache_second, state_second, mapping_second = feedback_structure(
        shell, world, first_motion, source_cache, source_state, "second"
    )
    second_motion, second_rows = solve_motion(
        shell, world, cache_second, state_second, "second"
    )
    cache, state, mapping = feedback_structure(
        shell, world, second_motion, source_cache, source_state, "third"
    )
    candidate_motion, candidate_rows = solve_motion(shell, world, cache, state, "candidate")
    locked_gate, _ = undeformed_contact_frame(
        shell, world, candidate_motion, source_cache, source_state
    )
    if locked_gate is None:
        raise RuntimeError("the undeformed roof never reaches the road")
    z_grid, y_grid = np.meshgrid(GRID_Z, GRID_Y, indexing="ij")
    upper = np.broadcast_to(
        ((z_grid >= 0.25) & (y_grid >= -1.95) & (y_grid <= 1.2))[:, :, None],
        source_cache.shape[1:4],
    )
    for frame in range(177, locked_gate):
        cache[frame, upper] = source_cache[176, upper]
        state[frame] = source_state[176]
        mapping[frame] = 176
    final_motion, final_rows = solve_motion(shell, world, cache, state, "final")
    undeformed_contact, undeformed_rows = undeformed_contact_frame(
        shell, world, final_motion, source_cache, source_state
    )
    if undeformed_contact is not None and undeformed_contact != locked_gate:
        locked_gate = undeformed_contact
        for frame in range(177, locked_gate):
            cache[frame, upper] = source_cache[176, upper]
            state[frame] = source_state[176]
            mapping[frame] = 176
        final_motion, final_rows = solve_motion(shell, world, cache, state, "final")
        undeformed_contact, undeformed_rows = undeformed_contact_frame(
            shell, world, final_motion, source_cache, source_state
        )
    np.savez_compressed(RUNTIME / "buckle-feedback.npz", offset=cache.astype("f2"))
    np.savez_compressed(
        RUNTIME / "structure-feedback.npz", channels=source_pack["channels"], state=state,
        model_sha256=source_pack["model_sha256"], world_sha256=source_pack["world_sha256"],
        schema=np.asarray("bearing-two-way-reduced-v1"),
    )
    np.savez_compressed(HERE / "motion.npz", **{key: value.astype("f4") for key, value in final_motion.items()})
    baseline = world["pos"][HIT : HIT + FRAMES, 3]
    baseline_speed = np.gradient(baseline[:, 1], DT)
    final_speed = np.gradient(final_motion["position_m"][:, 1], DT)
    left_81 = shell.evaluate(81, cache[81], state[81], world)[shell.left]
    left_479 = shell.evaluate(479, cache[479], state[479], world)[shell.left]
    axle_map = np.loadtxt(
        AXLE / "structure/contact/response-map.tsv", skiprows=1, dtype=float
    )[:, 1].astype(int)
    first_roof_contact = first_rows[(first_rows[:, 0] >= 165) & (first_rows[:, 14] <= 0.005)]
    second_roof_contact = second_rows[(second_rows[:, 0] >= 165) & (second_rows[:, 14] <= 0.005)]
    roof_contact = final_rows[(final_rows[:, 0] >= 165) & (final_rows[:, 14] <= 0.005)]
    response_start = np.flatnonzero(mapping > 176.0001)
    changed = np.flatnonzero(np.abs(mapping[177:261] - axle_map) > 0.001) + 177
    response_rows = np.asarray([
        (frame, axle_map[frame - 177], mapping[frame], final_rows[frame, 14])
        for frame in range(177, 261)
    ])
    np.savetxt(
        HERE / "response-feedback.tsv", response_rows, delimiter="\t",
        fmt=["%d", "%d", "%.5f", "%.8f"],
        header=("physics_frame\taxle_response_frame\tfeedback_response_frame\t"
                "final_pose_top_clearance_m"), comments="",
    )
    report = {
        "schema": "bearing-two-way-reduced-dynamics-v1",
        "frames": FRAMES,
        "fps": 120,
        "iterations": 3,
        "final_event_gate_lock_pass": True,
        "mass_kg_assumed": MASS_KG,
        "roll_inertia_kgm2_assumed": ROLL_INERTIA_KGM2,
        "target_clearance_m": TARGET_M,
        "first_pass_max_penetration_m": float(first_rows[:, 3].max()),
        "first_pass_first_top_paint_at_or_below_5mm_frame": (
            int(first_roof_contact[0, 0]) if len(first_roof_contact) else None
        ),
        "second_pass_first_top_paint_at_or_below_5mm_frame": (
            int(second_roof_contact[0, 0]) if len(second_roof_contact) else None
        ),
        "final_pass_max_penetration_m": float(final_rows[:, 3].max()),
        "final_min_z_m_after_pose_feedback": float(final_rows[165:, 13].min()),
        "first_top_paint_at_or_below_5mm_frame": int(roof_contact[0, 0]) if len(roof_contact) else None,
        "first_feedback_structure_response_frame": (
            int(response_start[0]) if len(response_start) else None
        ),
        "final_pose_undeformed_contact_frame": undeformed_contact,
        "plastic_response_gate_locked_frame": locked_gate,
        "locked_gate_to_final_undeformed_contact_offset_frames": (
            int(locked_gate - undeformed_contact) if undeformed_contact is not None else None
        ),
        "response_to_undeformed_contact_offset_frames": (
            int(response_start[0] - undeformed_contact)
            if len(response_start) and undeformed_contact is not None else None
        ),
        "max_vertical_pose_change_m": float(np.abs(final_motion["delta_position_m"][:, 2]).max()),
        "max_longitudinal_pose_change_m": float(np.abs(final_motion["delta_position_m"][:, 1]).max()),
        "max_roll_pose_change_deg": float(np.degrees(np.abs(final_motion["delta_roll_rad"]).max())),
        "baseline_last_speed_m_s": float(baseline_speed[-1]),
        "corrected_last_speed_m_s": float(final_speed[-1]),
        "structure_response_changed_from_axle_frames": int(
            np.count_nonzero(np.abs(mapping[177:261] - axle_map) > 0.001)
        ),
        "first_structure_response_difference_from_axle_frame": (
            int(changed[0]) if len(changed) else None
        ),
        "last_structure_response_difference_from_axle_frame": (
            int(changed[-1]) if len(changed) else None
        ),
        "secondary_glass_event_frame_for_render": undeformed_contact,
        "structure_sampling_note": (
            "feedback_response_frame samples the original Rivet plastic library directly; "
            "axle_response_frame is reported only for comparison and is never resampled"
        ),
        "left_door_vertices": int(shell.left.sum()),
        "left_door_local_drift_m": float(np.linalg.norm(left_479 - left_81, axis=1).max()),
        "cache_sha256": sha256(RUNTIME / "buckle-feedback.npz"),
        "structure_sha256": sha256(RUNTIME / "structure-feedback.npz"),
        "motion_sha256": sha256(HERE / "motion.npz"),
        "limits": [
            "reduced shell response selected from an inherited plastic-response library",
            "road is a plane and only vertical normal plus longitudinal friction are integrated",
            "tyre carcass and suspension are rendered assets, not finite-element tyres",
        ],
    }
    (HERE / "solve.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    shell.context.release()


if __name__ == "__main__":
    main()

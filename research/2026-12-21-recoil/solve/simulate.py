#!/usr/bin/env python3
"""Unified 480 Hz stunt solve for the Recoil collision and tow release.

The two pickups, both tension-only tow lines, the vault and the police sedan
share one MuJoCo world.  The sedan roof uses two custom elastoplastic contact
rails.  Their updated support height and reaction are fed back within every
physics step, so permanent roof crush changes the subsequent roll and slide.

Coordinate convention is X camera-right, Y forward and Z up.  Output rotations
map object-local coordinates into world coordinates.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import mujoco
import numpy as np


SOLVE_HZ = 480
OUTPUT_HZ = 120
DURATION = 13.0
DT = 1.0 / SOLVE_HZ
GRAVITY = 9.81
NAMES = ("gold", "blue", "vault", "police")
DIMS = np.array(((2.12, 5.65, 1.92), (2.12, 5.65, 1.92),
                 (3.40, 3.40, 3.10), (1.94, 4.96, 1.52)), dtype=np.float64)
MASSES = np.array((2860.0, 2860.0, 6800.0, 1900.0))
RELEASE_TIME = 9.5
ROPE_POINTS = 37


def smooth(a: float, b: float, value: float) -> float:
    u = float(np.clip((value - a) / (b - a), 0.0, 1.0))
    return u * u * (3.0 - 2.0 * u)


def body_xml(name: str, pos: tuple[float, float, float], mass: float,
             dims: tuple[float, float, float], kind: str) -> str:
    width, length, height = dims
    inertia = (mass * (length * length + height * height) / 12,
               mass * (width * width + height * height) / 12,
               mass * (length * length + width * width) / 12)
    if kind == "vault":
        geoms = f'''<geom name="{name}_box" type="box" size="{width/2} {length/2} {height/2}"
          friction=".34 .018 .003" solref=".006 1.9" solimp=".995 .9995 .0002" density="0"/>'''
    else:
        wheel_x = width * .40
        wheel_y = length * .31
        wheel_r = .38 if kind == "truck" else .35
        wheel_z = -height * (.35 if kind == "truck" else .27)
        wheel_friction = ".16 .008 .002" if kind == "truck" else ".24 .012 .003"
        collision = 'contype="0" conaffinity="0"' if kind == "truck" else ""
        wheels = "\n".join(
            f'<geom name="{name}_wheel_{i}" type="sphere" pos="{x} {y} {wheel_z}" '
            f'size="{wheel_r}" friction="{wheel_friction}" {collision} solref=".006 1.9" '
            'solimp=".995 .9995 .0002" density="0"/>'
            for i, (x, y) in enumerate(((-wheel_x, -wheel_y), (wheel_x, -wheel_y),
                                        (-wheel_x, wheel_y), (wheel_x, wheel_y))))
        lower_z = -height * .12
        geoms = f'''<geom name="{name}_lower" type="box" pos="0 0 {lower_z}" size="{width*.48} {length*.48} {height*.24}" {collision}
          friction=".64 .018 .003" solref=".007 1.8" solimp=".993 .999 .0003" density="0"/>
        <geom name="{name}_cabin" type="box" pos="0 {length*.04} {height*.19}" size="{width*.39} {length*.31} {height*.19}" {collision}
          friction=".58 .018 .003" solref=".007 1.8" solimp=".993 .999 .0003" density="0"/>
        {wheels}'''
    return f'''<body name="{name}" pos="{pos[0]} {pos[1]} {pos[2]}">
      <freejoint name="{name}_free"/>
      <inertial pos="0 0 0" mass="{mass}" diaginertia="{inertia[0]} {inertia[1]} {inertia[2]}"/>
      {geoms}
    </body>'''


def model_xml() -> str:
    bodies = (
        body_xml("gold", (-2.75, -5.0, .96), MASSES[0], tuple(DIMS[0]), "truck"),
        body_xml("blue", (2.75, -5.0, .96), MASSES[1], tuple(DIMS[1]), "truck"),
        body_xml("vault", (1.25, -12.20, 1.55), MASSES[2], tuple(DIMS[2]), "vault"),
        body_xml("police", (4.35, -2.5, .76), MASSES[3], tuple(DIMS[3]), "police"),
    )
    return f'''<mujoco model="recoil">
      <compiler angle="radian" inertiafromgeom="false"/>
      <option timestep="{DT}" gravity="0 0 -{GRAVITY}" integrator="implicitfast"
        cone="elliptic" iterations="90" tolerance="1e-10" impratio="12"/>
      <size nconmax="300" njmax="1200"/>
      <default><geom contype="1" conaffinity="1" condim="6" margin=".006" gap=".001"/></default>
      <worldbody>
        <geom name="road" type="plane" size="80 180 .1" pos="0 80 0"
          friction=".76 .022 .004" solref=".006 1.9" solimp=".995 .9995 .0002"/>
        <geom name="trip_curb" type="box" pos="5.75 16 .30" size=".24 70 .30"
          friction="1.28 .035 .007" solref=".005 2.0" solimp=".997 .9998 .0001"/>
        {''.join(bodies)}
      </worldbody>
    </mujoco>'''


def pose(data: mujoco.MjData, body: int) -> tuple[np.ndarray, np.ndarray]:
    return data.xpos[body].copy(), data.xmat[body].reshape(3, 3).copy()


def point_velocity(model: mujoco.MjModel, data: mujoco.MjData,
                   body: int, point: np.ndarray) -> np.ndarray:
    velocity = np.zeros(6)
    mujoco.mj_objectVelocity(model, data, mujoco.mjtObj.mjOBJ_BODY,
                             body, velocity, 0)
    return velocity[3:] + np.cross(velocity[:3], point - data.xipos[body])


def apply_force(model: mujoco.MjModel, data: mujoco.MjData, body: int,
                force: np.ndarray, point: np.ndarray) -> None:
    mujoco.mj_applyFT(model, data, force, np.zeros(3), point,
                      body, data.qfrc_applied)


def bodies_touch(model: mujoco.MjModel, data: mujoco.MjData,
                 first: int, second: int) -> bool:
    wanted = {first, second}
    for index in range(data.ncon):
        contact = data.contact[index]
        if {model.geom_bodyid[contact.geom1], model.geom_bodyid[contact.geom2]} == wanted:
            return True
    return False


def truck_target(t: float, side: int) -> tuple[float, float, float]:
    # The rightward lane change winds up the vault.  Returning to the original
    # lanes turns that lateral velocity into the side impact.
    swing = 2.25 * smooth(.08, .58, t) * (1.0 - smooth(1.35, 2.25, t))
    separate = .65 * smooth(6.3, 7.7, t)
    x = (-2.75 if side == 0 else 2.75) + swing + (-separate if side == 0 else separate)
    speed = 18.5 - 3.0 * smooth(.35, 1.25, t) + 4.0 * smooth(2.0, 3.8, t)
    # Position is kept monotonic even while the velocity target changes.
    y = -5.0 + 18.5 * t - 3.0 * max(0.0, t - .35) * smooth(.35, 1.25, t)
    y += 4.0 * max(0.0, t - 2.0) * smooth(2.0, 3.8, t)
    return x, y, speed


def drive_truck(model: mujoco.MjModel, data: mujoco.MjData, body: int,
                side: int, t: float) -> None:
    position, rotation = pose(data, body)
    velocity = point_velocity(model, data, body, position)
    target_x, target_y, target_speed = truck_target(t, side)
    force = MASSES[side] * np.array((
        5.8 * (target_x - position[0]) - 3.7 * velocity[0],
        2.8 * (target_y - position[1]) + 3.0 * (target_speed - velocity[1]),
        0.0,
    ))
    norm = np.linalg.norm(force[:2])
    if norm > 95_000:
        force[:2] *= 95_000 / norm
    apply_force(model, data, body, force, position)
    forward = rotation @ np.array((0.0, 1.0, 0.0))
    yaw_error = math.atan2(-forward[0], forward[1])
    angular = np.zeros(6)
    mujoco.mj_objectVelocity(model, data, mujoco.mjtObj.mjOBJ_BODY,
                             body, angular, 0)
    # The visual tyres are rigid parts of the body.  Four independent vertical
    # spring/damper supports carry weight without giving those non-rotating
    # spheres longitudinal friction.  Applying support at each contact patch
    # also gives pitch/roll feedback instead of an artificial centre force.
    for local_x in (-DIMS[side, 0] * .40, DIMS[side, 0] * .40):
        for local_y in (-DIMS[side, 1] * .31, DIMS[side, 1] * .31):
            local_patch = np.array((local_x, local_y, -DIMS[side, 2] * .35))
            patch = position + rotation @ local_patch
            patch_velocity = point_velocity(model, data, body, patch)
            support = MASSES[side] * GRAVITY / 4.0
            support += 66_000 * (.288 - patch[2]) - 7_800 * patch_velocity[2]
            apply_force(model, data, body, np.array((0.0, 0.0, max(0.0, support))), patch)
    up = rotation @ np.array((0.0, 0.0, 1.0))
    level_torque = 95_000 * np.cross(up, np.array((0.0, 0.0, 1.0)))
    level_torque[:2] -= 24_000 * angular[:2]
    mujoco.mj_applyFT(model, data, np.zeros(3), level_torque,
                      position, body, data.qfrc_applied)
    data.qfrc_applied[model.body_dofadr[body] + 5] += -48_000 * yaw_error - 11_000 * angular[2]


def rope(model: mujoco.MjModel, data: mujoco.MjData, truck: int, vault: int,
         side: int, rest: float, enabled: bool) -> tuple[float, np.ndarray, np.ndarray]:
    truck_pos, truck_rot = pose(data, truck)
    vault_pos, vault_rot = pose(data, vault)
    # Both ends sit near bumper height so rope tension does not unrealistically
    # hoist either the trucks or the vault during the high-load wind-up.
    truck_local = np.array((0.0, -DIMS[side, 1] * .48, -.51))
    vault_local = np.array(((-1.0 if side == 0 else 1.0), DIMS[2, 1] * .48, -1.10))
    front = truck_pos + truck_rot @ truck_local
    rear = vault_pos + vault_rot @ vault_local
    delta = front - rear
    length = float(np.linalg.norm(delta))
    direction = delta / max(length, 1e-9)
    relative = point_velocity(model, data, truck, front) - point_velocity(model, data, vault, rear)
    tension = max(0.0, 105_000 * (length - rest) + 8_600 * np.dot(relative, direction)) if enabled else 0.0
    tension = min(tension, 110_000.0)
    force = tension * direction
    if enabled:
        apply_force(model, data, truck, -force, front)
        apply_force(model, data, vault, force, rear)
    return tension, front, rear


def roof_contact(model: mujoco.MjModel, data: mujoco.MjData, police: int,
                 plastic: np.ndarray, plastic_rate: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    position, rotation = pose(data, police)
    reactions = np.zeros(2)
    # Local +Z is the roof.  Shrinking this support coordinate is permanent
    # roof/door-frame collapse and directly changes the next contact force.
    for index, local_x in enumerate((-.66, .66)):
        local = np.array((local_x, .10, .68 - plastic[index]))
        point = position + rotation @ local
        velocity = point_velocity(model, data, police, point)
        penetration = max(0.0, .018 - point[2])
        closing = max(0.0, -velocity[2])
        force = min(220_000.0, 2_650_000 * penetration + 31_000 * closing)
        yield_force = 42_000 + 290_000 * plastic[index]
        plastic_rate[index] = np.clip((force - yield_force) / 68_000, 0.0, 1.65)
        plastic[index] = min(.19, plastic[index] + plastic_rate[index] * DT)
        reactions[index] = force
        if force > 0:
            apply_force(model, data, police, np.array((0.0, 0.0, force)), point)
    return plastic, reactions, float(np.sum(reactions))


def cable_after_release(points: np.ndarray, velocity: np.ndarray,
                        vault_hook: np.ndarray, segment: float) -> tuple[np.ndarray, np.ndarray]:
    old = points.copy()
    velocity[:, 2] -= GRAVITY * DT
    velocity *= .9992
    points += velocity * DT
    points[-1] = vault_hook
    # Inextensible PBD chain, fixed only at the vault end.
    inverse_mass = np.ones(len(points)); inverse_mass[-1] = 0.0
    for _ in range(12):
        for parity in (0, 1):
            for i in range(parity, len(points) - 1, 2):
                delta = points[i + 1] - points[i]
                length = np.linalg.norm(delta)
                error = delta * ((length - segment) / max(length, 1e-9))
                weight = inverse_mass[i] + inverse_mass[i + 1]
                if weight:
                    points[i] += error * inverse_mass[i] / weight
                    points[i + 1] -= error * inverse_mass[i + 1] / weight
        below = points[:, 2] < .035
        points[below, 2] = .035
    velocity = (points - old) / DT
    grounded = points[:, 2] <= .03501
    velocity[grounded, 2] = np.maximum(0.0, -velocity[grounded, 2] * .16)
    velocity[grounded, :2] *= .982
    velocity[-1] = 0.0
    return points, velocity


def run(output: Path, crush_feedback: bool = True) -> dict:
    model = mujoco.MjModel.from_xml_string(model_xml())
    data = mujoco.MjData(model)
    bodies = [mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, name) for name in NAMES]
    mujoco.mj_forward(model, data)
    # The target is same-direction traffic, not a static obstacle.
    data.qvel[model.body_dofadr[bodies[3]] + 1] = 6.0
    mujoco.mj_forward(model, data)
    # Rest lengths are measured from the same anchors used by the force law.
    initial = [rope(model, data, bodies[s], bodies[2], s, 0.0, False) for s in (0, 1)]
    rest = np.array([np.linalg.norm(x[1] - x[2]) * .985 for x in initial])
    count = round(DURATION * OUTPUT_HZ) + 1
    position = np.zeros((count, 4, 3), np.float32)
    rotation = np.zeros((count, 4, 3, 3), np.float32)
    tension = np.zeros((count, 2), np.float32)
    hooks = np.zeros((count, 2, 2, 3), np.float32)
    crush = np.zeros((count, 2), np.float32)
    reaction = np.zeros((count, 2), np.float32)
    rope_points = np.zeros((count, 2, ROPE_POINTS, 3), np.float32)
    cable_pos: list[np.ndarray | None] = [None, None]
    cable_vel: list[np.ndarray | None] = [None, None]
    plastic = np.zeros(2)
    plastic_rate = np.zeros(2)
    events: dict[str, int | None] = {key: None for key in
        ("vault_police_contact", "police_lift", "police_side", "roof_contact",
         "police_inverted", "police_stopped", "release", "left_hook_ground", "right_hook_ground")}
    output_index = 0
    contact_active = False
    impact_time: float | None = None
    previous_police = None
    stable = 0
    for step in range(round(DURATION * SOLVE_HZ) + 1):
        t = step / SOLVE_HZ
        data.qfrc_applied[:] = 0
        mujoco.mj_step1(model, data)
        drive_truck(model, data, bodies[0], 0, t)
        drive_truck(model, data, bodies[1], 1, t)
        enabled = t < RELEASE_TIME
        current_tension = np.zeros(2)
        current_hooks = np.zeros((2, 2, 3))
        for side in (0, 1):
            current_tension[side], current_hooks[side, 0], current_hooks[side, 1] = rope(
                model, data, bodies[side], bodies[2], side, rest[side], enabled)
        if impact_time is None and bodies_touch(model, data, bodies[2], bodies[3]):
            impact_time = t
        if impact_time is not None and t - impact_time < .20:
            # Reduced-order door/rocker intrusion impulse.  The force acts at
            # the left belt line, not the police centre, so the same impulse
            # both translates the sedan into the curb and trips it about +Y.
            phase = (t - impact_time) / .20
            magnitude = 128_000.0 * (1.0 - phase) ** 1.35
            police_pos, police_rot = pose(data, bodies[3])
            vault_pos, _ = pose(data, bodies[2])
            strike = police_pos + police_rot @ np.array((-.88, -.10, .46))
            collision_force = np.array((magnitude, 0.0, 0.0))
            apply_force(model, data, bodies[3], collision_force, strike)
            apply_force(model, data, bodies[2], -collision_force, vault_pos)
        if crush_feedback:
            plastic, current_reaction, _ = roof_contact(model, data, bodies[3], plastic, plastic_rate)
        else:
            current_reaction = np.zeros(2)
        # Aerodynamic and rolling losses prevent a long frictionless-looking tail.
        for body, drag in ((bodies[2], 95.0), (bodies[3], 155.0)):
            centre = data.xpos[body].copy()
            velocity = point_velocity(model, data, body, centre)
            apply_force(model, data, body, -drag * velocity * np.maximum(1.0, np.abs(velocity)), centre)
        mujoco.mj_step2(model, data)
        # Release cable particles advance at solver rate and remain attached to the vault.
        if not enabled:
            if events["release"] is None:
                events["release"] = round(t * OUTPUT_HZ)
                for side in (0, 1):
                    line = np.linspace(current_hooks[side, 0], current_hooks[side, 1], ROPE_POINTS)
                    line[:, 2] -= .11 * np.sin(np.linspace(0, math.pi, ROPE_POINTS))
                    cable_pos[side] = line
                    cable_vel[side] = np.tile(point_velocity(model, data, bodies[side], current_hooks[side, 0]), (ROPE_POINTS, 1))
            for side in (0, 1):
                assert cable_pos[side] is not None and cable_vel[side] is not None
                cable_pos[side], cable_vel[side] = cable_after_release(
                    cable_pos[side], cable_vel[side], current_hooks[side, 1], rest[side] / (ROPE_POINTS - 1))
                current_hooks[side, 0] = cable_pos[side][0]
        if step % (SOLVE_HZ // OUTPUT_HZ):
            continue
        for i, body in enumerate(bodies):
            position[output_index, i], rotation[output_index, i] = pose(data, body)
        tension[output_index] = current_tension
        hooks[output_index] = current_hooks
        crush[output_index] = plastic
        reaction[output_index] = current_reaction
        for side in (0, 1):
            if enabled:
                line = np.linspace(current_hooks[side, 0], current_hooks[side, 1], ROPE_POINTS)
                line[:, 2] -= .11 * np.sin(np.linspace(0, math.pi, ROPE_POINTS))
                rope_points[output_index, side] = line
            else:
                rope_points[output_index, side] = cable_pos[side]
                if events[("left_hook_ground", "right_hook_ground")[side]] is None and cable_pos[side][0, 2] <= .036:
                    events[("left_hook_ground", "right_hook_ground")[side]] = output_index
        police_pos, police_rot = pose(data, bodies[3])
        up = police_rot @ np.array((0.0, 0.0, 1.0))
        if previous_police is not None:
            speed = np.linalg.norm((police_pos - previous_police) * OUTPUT_HZ)
        else:
            speed = 0.0
        previous_police = police_pos.copy()
        # Detect vault/police contact by MuJoCo contact names.
        touching = False
        for contact_index in range(data.ncon):
            contact = data.contact[contact_index]
            names = {model.geom_bodyid[contact.geom1], model.geom_bodyid[contact.geom2]}
            if bodies[2] in names and bodies[3] in names:
                touching = True
                break
        if touching and not contact_active and events["vault_police_contact"] is None:
            events["vault_police_contact"] = output_index
        contact_active = touching
        if events["police_lift"] is None and abs(up[0]) > .18:
            events["police_lift"] = output_index
        if events["police_side"] is None and abs(up[0]) > .86:
            events["police_side"] = output_index
        if events["roof_contact"] is None and current_reaction.max() > 5_000:
            events["roof_contact"] = output_index
        if events["police_inverted"] is None and up[2] < -.92:
            events["police_inverted"] = output_index
        if events["police_inverted"] is not None and speed < .12:
            stable += 1
            if stable >= OUTPUT_HZ // 2 and events["police_stopped"] is None:
                events["police_stopped"] = output_index - stable + 1
        else:
            stable = 0
        output_index += 1
    assert output_index == count
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / ("world.npz" if crush_feedback else "world-no-crush.npz"),
        schema=np.asarray("recoil-unified-world-v1"), hz=np.asarray(OUTPUT_HZ), solve_hz=np.asarray(SOLVE_HZ),
        names=np.asarray(NAMES), dimensions=DIMS.astype(np.float32), masses=MASSES.astype(np.float32),
        pos=position, rot=rotation, tension=tension, hooks=hooks, rope_points=rope_points,
        crush=crush, roof_reaction=reaction, release_time=np.asarray(RELEASE_TIME),
        rope_rest=rest.astype(np.float32))
    return {"schema": "recoil-unified-world-v1", "hz": OUTPUT_HZ, "solve_hz": SOLVE_HZ,
            "duration_s": DURATION, "frames": count, "events": events,
            "maximum_tension_kn": np.round(tension.max(axis=0) / 1000, 3).tolist(),
            "maximum_roof_crush_m": np.round(crush.max(axis=0), 6).tolist(),
            "maximum_roof_reaction_kn": np.round(reaction.max(axis=0) / 1000, 3).tolist(),
            "final_police_position_m": np.round(position[-1, 3], 4).tolist()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--no-crush-control", action="store_true")
    args = parser.parse_args()
    report = run(args.output, True)
    if args.no_crush_control:
        control = run(args.output, False)
        report["no_crush_control"] = control
    target = args.output / "report.json"
    target.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

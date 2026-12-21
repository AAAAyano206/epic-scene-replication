#!/usr/bin/env python3
"""Deterministic 480 Hz reduced-order solve for the Recoil stunt.

The solve keeps all actors on one clock and exchanges paired forces between
the vault and police car.  It deliberately models rolling vehicles in the
road plane instead of using non-rotating rigid tyre spheres.  The police car
adds a free roll coordinate, a curb reaction, and two permanent roof-crush
coordinates which change its ground-support envelope after impact.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np


SOLVE_HZ = 480
OUTPUT_HZ = 120
DT = 1.0 / SOLVE_HZ
DURATION = 17.0
RELEASE_TIME = 9.5
NAMES = ("gold", "blue", "vault", "police")
DIMS = np.array(((2.12, 5.65, 1.92), (2.12, 5.65, 1.92),
                 (3.40, 3.40, 3.10), (1.94, 4.96, 1.52)), np.float64)
MASSES = np.array((2860.0, 2860.0, 6800.0, 1900.0))
ROPE_POINTS = 37
CURB_FACE_X = 5.62
CURB_TOP_Z = .28
CURB_Y_MIN = 6.0
CURB_Y_MAX = 13.5


def smooth(a: float, b: float, value: float) -> float:
    u = float(np.clip((value - a) / (b - a), 0.0, 1.0))
    return u * u * (3.0 - 2.0 * u)


def yaw_matrix(yaw: float) -> np.ndarray:
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array(((c, s, 0.0), (-s, c, 0.0), (0.0, 0.0, 1.0)))


def roll_y_matrix(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array(((c, 0.0, s), (0.0, 1.0, 0.0), (-s, 0.0, c)))


def truck_pose(t: float, side: int) -> tuple[np.ndarray, np.ndarray]:
    def follow(t):
        x = (-4.3, 1.1)[side] + 1.35*smooth(-.35,1.6,t) + (-.71,.71)[side]*smooth(5.,8.,t)
        y = 10.0 + 20*t + math.log1p(math.exp((t-6)*2))
        return np.array([x,y,.96])
    a = follow(t)
    d = follow(t+.0001)-a
    return a,yaw_matrix(math.atan2(d[0],d[1]))


def decelerate(velocity: np.ndarray, acceleration: float) -> np.ndarray:
    speed = float(np.linalg.norm(velocity))
    if speed == 0.0:
        return velocity
    return velocity * max(0.0, 1.0 - acceleration * DT / speed)


def cable_step(points: np.ndarray, velocity: np.ndarray,
               vault_hook: np.ndarray, segment: float) -> tuple[np.ndarray, np.ndarray]:
    old = points.copy()
    velocity[:, 2] -= 9.81 * DT
    points += velocity * DT
    points[-1] = vault_hook
    for _ in range(9):
        for parity in (0,1):
            a=points[parity:-1:2];b=points[parity+1::2]
            d=b-a;ratio=np.maximum(0.,1.-segment/np.sqrt(np.sum(d*d,axis=1)+1e-14))
            diff=.5*d*ratio[:,None]
            if parity:diff[-1]*=2.
            # A forged shackle has six times one segment node's mass.
            if not parity:
                b[0]-=diff[0]*10/7
                diff[0]*=2/7
            a+=diff;b-=diff;points[-1]=vault_hook
        points[:,2]=np.maximum(.025,points[:,2])
    velocity=(points-old)/DT
    grounded=points[:,2]<.02501
    velocity[grounded,2]=0.
    tangent=velocity[grounded,:2]
    tangent*=np.maximum(0.,1.-DT*3.95/(np.linalg.norm(tangent,axis=1,keepdims=True)+1.e-7))
    # Extra transverse resistance at the wet pavement, along the vehicle tracks.
    tangent[:,0]*=math.exp(-DT*1.55)
    velocity[grounded,:2]=tangent
    return points, velocity


def run(output: Path, crush_feedback: bool) -> dict:
    frames = round(DURATION * OUTPUT_HZ) + 1
    pos = np.zeros((frames, 4, 3), np.float32)
    rot = np.zeros((frames, 4, 3, 3), np.float32)
    tension = np.zeros((frames, 2), np.float32)
    hooks = np.zeros((frames, 2, 2, 3), np.float32)
    crush_out = np.zeros((frames, 2), np.float32)
    reaction = np.zeros((frames, 2), np.float32)
    rope_points = np.zeros((frames, 2, ROPE_POINTS, 3), np.float32)

    vault_xy = np.array((-1.6, -2.90)); vault_v = np.array((6.42, 19.9))
    vault_yaw = 0.0; vault_w = 0.0
    police_xy = np.array((4.60, 0.0)); police_v = np.array((0.0, 17.4))
    roll = 0.0; roll_w = 0.0; police_z=.756; vz=0.0
    plastic = np.zeros(2)
    inertia_vault = MASSES[2] * (DIMS[2, 0] ** 2 + DIMS[2, 1] ** 2) / 12.0
    inertia_roll = MASSES[3] * (DIMS[3, 0] ** 2 + DIMS[3, 2] ** 2) / 12.0
    cable_pos: list[np.ndarray | None] = [None, None]
    cable_vel: list[np.ndarray | None] = [None, None]
    cable_segment = np.zeros(2)
    truck_offset = np.zeros((2, 2)); truck_offset_v = np.zeros((2, 2))
    impact_started: float | None = None
    stop_run = 0
    events: dict[str, int | None] = {key: None for key in
        ("vault_police_contact", "police_lift", "police_side", "roof_contact",
         "police_inverted", "police_stopped", "release", "left_hook_ground",
         "right_hook_ground")}

    # The force law and rest length use the same anchors.
    truck0 = [truck_pose(0.0, side) for side in (0, 1)]
    vault_r = yaw_matrix(vault_yaw)
    initial_hooks = []
    for side in (0, 1):
        front = truck0[side][0] + truck0[side][1] @ np.array((0.0, -2.70, -.51))
        rear = np.r_[vault_xy, 1.55] + vault_r @ np.array(((-1.0, 1.0)[side], 1.67, -1.10))
        initial_hooks.append((front, rear))
    rest = np.array([np.linalg.norm(a - b) * .998 for a, b in initial_hooks])

    out = 0
    impulses=np.zeros((frames,5))
    for step in range(round(DURATION * SOLVE_HZ) + 1):
        t = step * DT
        truck = [truck_pose(t, side) for side in (0, 1)]
        for side in (0, 1):
            truck[side][0][:2] += truck_offset[side]
        vault_r = yaw_matrix(vault_yaw)
        force_vault = np.zeros(2); torque_vault = 0.0
        force_truck = np.zeros((2, 2))
        current_tension = np.zeros(2); current_hooks = np.zeros((2, 2, 3))
        enabled = t < RELEASE_TIME
        for side in (0, 1):
            front = truck[side][0] + truck[side][1] @ np.array((0.0, -2.70, -.51))
            local_rear = np.array(((-1.0, 1.0)[side], 1.67, -1.10))
            rear = np.r_[vault_xy, 1.55] + vault_r @ local_rear
            current_hooks[side] = (front, rear)
            delta = front[:2] - rear[:2]
            length = float(np.linalg.norm(front - rear))
            direction = delta / max(np.linalg.norm(delta), 1e-9)
            target_now = truck_pose(t, side)[0][:2]
            target_next = truck_pose(t + DT, side)[0][:2]
            truck_velocity = (target_next - target_now) / DT + truck_offset_v[side]
            arm=(vault_r @ local_rear)[:2]
            rear_velocity = vault_v + vault_w * np.array((arm[1], -arm[0]))
            extension_rate = float(np.dot(truck_velocity - rear_velocity, direction))
            value = max(0.0, 565_000 * (length - rest[side]) + 42_000 * extension_rate) if enabled else 0.0
            value = min(value, 110_000.0)
            current_tension[side] = value
            rope_force = value * direction
            force_vault += rope_force
            force_truck[side] -= rope_force
            arm = (vault_r @ local_rear)[:2]
            torque_vault -= arm[0] * rope_force[1] - arm[1] * rope_force[0]

        for side in (0, 1):
            offset_acc = force_truck[side] / MASSES[side]
            offset_acc += -15.0 * truck_offset[side] - 7.0 * truck_offset_v[side]
            truck_offset_v[side] += offset_acc * DT
            truck_offset[side] += truck_offset_v[side] * DT

        # Roll, heave and lateral motion are spatial DOFs. Each force is
        # evaluated at its current point, including local angular velocity.
        sn,cs=math.sin(roll),math.cos(roll)
        mass=MASSES[3]
        ax=0.;az=-9.81*mass;torque=-1340*roll_w;friction=0.
        nodes=[(-.84,-.76),(.84,-.76),(-.96,-.38),(.96,-.38),
               (-.97,.18),(.97,.18),(-.62,.712-plastic[0]),(.62,.712-plastic[1]),
               (-.285,.759-plastic[0]),(.285,.759-plastic[1])]
        shape=[(cs*x+sn*z,cs*z-sn*x)for x,z in nodes]
        # Project the rotated right edge of the vault against the sedan.
        extents=[(cs0*1.7+sn0*y,-sn0*1.7+cs0*y)for cs0,sn0 in [(vault_r[0,0],vault_r[0,1])]for y in [-1.7,1.7]]
        armx,army=max(extents)
        dx,dz=min(shape)
        overlap=2.44-abs(vault_xy[1]+army-police_xy[1])
        gap=vault_xy[0]+armx-police_xy[0]-dx
        if overlap>0 and gap>0 and vault_xy[0]<police_xy[0]:
            # The side face distributes load along the door and window belt.
            height=max(.28,dz)
            closing=vault_v[0]+vault_w*army-police_v[0]-roll_w*height
            hit=max(0.,2.3e6*gap+63000*closing)
            if hit>0 and impact_started is None:
                impact_started=t;events['vault_police_contact']=math.ceil(t*OUTPUT_HZ)
            ax+=hit;torque+=hit*height
            force_vault[0]-=hit;torque_vault-=army*hit
            tang=hit*.19*math.tanh((vault_v[1]-police_v[1])/.9)
            force_vault[1]-=tang;police_v[1]+=tang*DT/mass
            impulses[out,0]+=hit*DT
        for k,(x,z) in enumerate(shape):
            u=police_v[0]+z*roll_w
            h=police_z+z
            if CURB_Y_MIN<police_xy[1]<CURB_Y_MAX and h<CURB_TOP_Z:
                penetration=police_xy[0]+x-CURB_FACE_X
                if penetration>0:
                    side=max(0.,3.6e6*penetration+104000*u)
                    ax-=side;torque-=z*side
                    impulses[out,1]+=side*DT
            if h>=0:continue
            speed=vz-x*roll_w
            normal=max(0.,-2.6e6*h-54000*speed)
            if k>=6:
                j=k%2
                if crush_feedback:
                    rate=min(3.5,max(0.,(normal-20500-123000*plastic[j])/21100))
                    plastic[j]=min(.238,plastic[j]+rate*DT)
                    normal=max(0.,normal-12100*rate)
                if normal>500 and events['roof_contact'] is None:events['roof_contact']=math.ceil(t*OUTPUT_HZ)
                reaction[out,j]=max(reaction[out,j],normal)
            sideways=-normal*(.85 if k<2 else .36)*math.tanh(u/.49)
            friction+=normal*(.024 if k<2 else .515)
            ax+=sideways;az+=normal;torque+=z*sideways-x*normal
        force_vault-=23000*vault_v/max(.04,np.linalg.norm(vault_v))
        vault_v+=force_vault/MASSES[2]*DT
        if not enabled:vault_v=decelerate(vault_v,1.47)
        vault_xy+=vault_v*DT
        vault_w+=(torque_vault-21500*vault_w)/inertia_vault*DT
        vault_yaw+=vault_w*DT
        police_v[0]+=ax*DT/mass
        police_v[1]=max(0.,police_v[1]-friction*DT/mass)
        vz+=az*DT/mass;police_z+=vz*DT
        police_xy+=police_v*DT
        roll_w+=torque/inertia_roll*DT
        roll+=roll_w*DT
        impulses[out,2:]=[roll,roll_w,police_v[1]]

        if not enabled:
            if events["release"] is None:
                events["release"] = round(t * OUTPUT_HZ)
                for side in (0, 1):
                    cable_pos[side] = np.linspace(current_hooks[side, 0], current_hooks[side, 1], ROPE_POINTS)
                    cable_pos[side][:, 2] -= .07 * np.sin(np.linspace(0, math.pi, ROPE_POINTS))
                    cable_segment[side] = np.linalg.norm(np.diff(cable_pos[side], axis=0), axis=1).sum() / (ROPE_POINTS - 1)
                    cable_vel[side] = np.zeros((ROPE_POINTS, 3))
                    terminal=(truck_pose(t+DT,side)[0][:2]-truck[side][0][:2]+truck_offset[side])/DT+truck_offset_v[side]
                    cable_vel[side][:,:2] = np.linspace(terminal,vault_v,ROPE_POINTS)
            for side in (0, 1):
                assert cable_pos[side] is not None and cable_vel[side] is not None
                if t>RELEASE_TIME:cable_pos[side], cable_vel[side] = cable_step(
                    cable_pos[side], cable_vel[side], current_hooks[side, 1], cable_segment[side])
                current_hooks[side, 0] = cable_pos[side][0]

        if step % (SOLVE_HZ // OUTPUT_HZ):
            continue
        for side in (0, 1):
            pos[out, side] = truck[side][0]; rot[out, side] = truck[side][1]
        pos[out, 2] = (*vault_xy, 1.55); rot[out, 2] = yaw_matrix(vault_yaw)
        pos[out, 3] = (*police_xy, police_z); rot[out, 3] = roll_y_matrix(roll)
        if enabled:
            for side in (0,1):
                current_hooks[side,1]=pos[out,2]+rot[out,2] @ np.array((2*side-1,1.67,-1.10))
        tension[out] = current_tension; hooks[out] = current_hooks; crush_out[out] = plastic
        for side in (0, 1):
            if enabled:
                line = np.linspace(current_hooks[side, 0], current_hooks[side, 1], ROPE_POINTS)
                line[:, 2] -= .07 * np.sin(np.linspace(0, math.pi, ROPE_POINTS))
                rope_points[out, side] = line
            else:
                rope_points[out, side] = cable_pos[side]
                key = ("left_hook_ground", "right_hook_ground")[side]
                if events[key] is None and cable_pos[side][0, 2] <= .026:
                    events[key] = out
        up = rot[out, 3, :, 2]
        if events["police_lift"] is None and abs(up[0]) > .18: events["police_lift"] = out
        if events["police_side"] is None and abs(up[0]) > .86: events["police_side"] = out
        if events["police_inverted"] is None and up[2] < -.92: events["police_inverted"] = out
        if events["police_inverted"] is not None and np.linalg.norm(police_v) < .12 and abs(roll_w) < .03:
            stop_run += 1
            if stop_run >= 60 and events["police_stopped"] is None:
                events["police_stopped"] = out - 59
        else:
            stop_run = 0
        out += 1

    target = output / ("world.npz" if crush_feedback else "world-no-crush.npz")
    np.savez_compressed(target, schema=np.asarray("recoil-unified-world-v3"),
        hz=np.asarray(OUTPUT_HZ), solve_hz=np.asarray(SOLVE_HZ), names=np.asarray(NAMES),
        dimensions=DIMS.astype(np.float32), masses=MASSES.astype(np.float32), pos=pos, rot=rot,
        tension=tension, hooks=hooks, rope_points=rope_points, crush=crush_out,
        ledger=impulses,roof_reaction=reaction, release_time=np.asarray(RELEASE_TIME), rope_rest=rest.astype(np.float32),
        curb_face_x=np.asarray(CURB_FACE_X), curb_top_z=np.asarray(CURB_TOP_Z))
    inverted = events["police_inverted"]
    stop = events["police_stopped"]
    return {"schema": "recoil-unified-world-v3", "hz": OUTPUT_HZ, "solve_hz": SOLVE_HZ,
        "duration_s": DURATION, "frames": frames, "events": events,
        "impact_time_s": None if impact_started is None else round(impact_started, 4),
        "impact_position_m": None if events["vault_police_contact"] is None else
            np.round(pos[events["vault_police_contact"], 3], 4).tolist(),
        "curb": {"inner_face_x_m": CURB_FACE_X, "top_z_m": CURB_TOP_Z,
                 "y_range_m": [CURB_Y_MIN, CURB_Y_MAX]},
        "maximum_tension_kn": np.round(tension.max(axis=0) / 1000, 3).tolist(),
        "maximum_roof_crush_m": np.round(crush_out.max(axis=0), 6).tolist(),
        "maximum_roof_reaction_kn": np.round(reaction.max(axis=0) / 1000, 3).tolist(),
        "inverted_to_stop_s": None if inverted is None or stop is None else round((stop-inverted)/OUTPUT_HZ, 3),
        "final_speeds_mps": {"vault": round(float(np.linalg.norm(vault_v)), 4),
                             "police": round(float(np.linalg.norm(police_v)), 4)},
        "cache_sha256": hashlib.sha256(target.read_bytes()).hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--no-crush-control", action="store_true")
    args = parser.parse_args(); args.output.mkdir(parents=True, exist_ok=True)
    report = run(args.output, True)
    if args.no_crush_control:
        report["no_crush_control"] = run(args.output, False)
    (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

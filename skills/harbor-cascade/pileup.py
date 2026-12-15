"""Coupled harbour pile-up with deformable traffic vehicles.

The original four-vehicle take is retained verbatim until an extra vehicle
reaches it.  Extra vehicles are free six-degree-of-freedom bodies.  Their nose
and tail structures use plastic slide joints, so every later motion is a
consequence of MuJoCo contacts rather than keyed animation.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import mujoco as mj
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "research/2026-12-14-harbor-cascade"
LOG = BASE / "logs"
SOURCE = ROOT / "skills/harbor-impact/solve.py"
HZ = 480
RECORD_RATE = 96
DT = 1 / HZ
CORE = ("black", "silver", "bus", "amber")


def _load_source():
    spec = importlib.util.spec_from_file_location("harbor_impact_solve", SOURCE)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(module)
    return module


SOURCE_SOLVER = _load_source()
SOURCE_PARAMS = json.loads(
    (ROOT / "research/2026-12-14-harbor-impact/logs/take.json").read_text()
)


@dataclass(frozen=True)
class Extra:
    name: str
    scene_root: str
    model: str
    x: float
    y: float
    speed: float
    yaw: float
    mass: float
    width: float
    length: float
    height: float
    wheel_radius: float
    wheelbase: float
    crush: float = 0.54


EXTRAS = (
    # Same-direction traffic reaches the stopped amber car after the first
    # rollover.  The longitudinal spacing makes the second and third impacts
    # depend on their leaders actually slowing down.
    Extra(
        "a0",
        "Approach.0.0",
        "sedan",
        -1.35,
        -77.6,
        20.0,
        0.0,
        1540,
        1.90,
        4.68,
        1.47,
        0.34,
        1.39,
    ),
    Extra(
        "a1",
        "Approach.0.1",
        "suv",
        0.68,
        -97.9,
        21.1,
        0.0,
        2100,
        2.00,
        4.91,
        1.78,
        0.39,
        1.45,
    ),
    Extra(
        "a2",
        "Approach.0.2",
        "sedan",
        0.77,
        -119.5,
        22.0,
        0.0,
        1540,
        1.90,
        4.68,
        1.47,
        0.34,
        1.39,
    ),
    # Oncoming traffic meets the already rolled black SUV.  A second vehicle
    # can only reach the obstruction after b0 has transferred its momentum.
    Extra(
        "b0",
        "Queue.15",
        "sedan",
        -0.55,
        91.5,
        8.1,
        math.pi,
        1570,
        1.90,
        4.68,
        1.47,
        0.34,
        1.39,
    ),
    Extra(
        "b1",
        "Queue.16",
        "suv",
        -0.48,
        105.4,
        9.0,
        math.pi,
        2130,
        2.00,
        4.91,
        1.78,
        0.39,
        1.45,
    ),
    Extra(
        "b2",
        "Queue.17",
        "sedan",
        -0.60,
        121.2,
        9.6,
        math.pi,
        1570,
        1.90,
        4.68,
        1.47,
        0.34,
        1.39,
    ),
)

# Elastic-perfectly-plastic longitudinal structure.  The applied force is a
# constitutive law, not an animation controller: the irreversible rest value
# advances only after the simulated joint exceeds its yield displacement.
CRUSH_LAW = {
    "outer": {"stiffness": 8_000_000.0, "damping": 12_000.0, "yield": 0.008},
    "inner": {"stiffness": 12_000_000.0, "damping": 18_000.0, "yield": 0.012},
}


def _numbers(values) -> str:
    return " ".join(f"{value:.8f}" for value in values)


def _extra_xml(item: Extra) -> str:
    half_width = item.width / 2
    half_length = item.length / 2
    belt = 0.89 if item.model == "sedan" else 1.10
    com = 0.59 if item.model == "sedan" else 0.82
    inertia = [
        item.mass * value * 0.078
        for value in (
            item.length**2 + item.height**2,
            item.width**2 + item.height**2,
            item.width**2 + item.length**2,
        )
    ]
    result = f'''<body name="{item.name}" pos="{item.x} {item.y} .002" euler="0 0 {item.yaw}">
    <freejoint name="{item.name}"/>
    <inertial pos="0 0 {com}" mass="{item.mass}" diaginertia="{_numbers(inertia)}"/>
    <geom name="{item.name}.cell" type="box" size="{half_width * 0.97} {half_length - 0.58} {(belt - 0.18) / 2}" pos="0 0 {(belt + 0.18) / 2}"/>
    <geom name="{item.name}.roof" type="box" size="{half_width * 0.82} {1.10 if item.model == "sedan" else 1.54} {(item.height - belt) / 2}" pos="0 -.18 {(belt + item.height) / 2}"/>'''
    # The nose and tail have two serial plastic joints.  The outer rail crushes
    # first, then the inner rail.  There is damping and dry friction but no
    # spring, leaving a measurable permanent set after unloading.
    for side in (-1, 1):
        label = "bow" if side > 0 else "aft"
        y = side * (half_length - 0.29)
        result += f'''<body name="{item.name}.{label}.inner" pos="0 0 0">
        <joint name="{item.name}.{label}.inner" type="slide" axis="0 {-side} 0" limited="true" range="-.004 {item.crush * 0.58}" armature="18" solreflimit=".004 1"/>
        <inertial pos="0 {side * (half_length - 0.57)} .57" mass="39" diaginertia="16 21 24"/>
        <geom name="{item.name}.{label}.rail" type="box" size="{half_width * 0.91} .28 {(belt - 0.24) / 2}" pos="0 {side * (half_length - 0.57)} {(belt + 0.24) / 2}"/>
        <body name="{item.name}.{label}.outer" pos="0 0 0">
        <joint name="{item.name}.{label}.outer" type="slide" axis="0 {-side} 0" limited="true" range="-.004 {item.crush * 0.42}" armature="11" solreflimit=".004 1"/>
        <inertial pos="0 {y} .53" mass="22" diaginertia="9 12 15"/>
        <geom name="{item.name}.{label}.bumper" type="box" size="{half_width * 0.96} .29 {(belt - 0.22) / 2}" pos="0 {y} {(belt + 0.22) / 2}"/>
        </body></body>'''
    for index, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        result += f'''<body name="{item.name}.wheel{index}" pos="{sx * (half_width - 0.153)} {sy * item.wheelbase} {item.wheel_radius}">
        <joint name="{item.name}.wheel{index}" type="hinge" axis="1 0 0" damping=".032"/>
        <geom name="{item.name}.tire{index}" type="sphere" size="{item.wheel_radius}" mass="21" friction=".79 .008 .001" solref=".009 1" contype="2" conaffinity="0"/>
        </body>'''
    return result + "</body>"


def world(extras=EXTRAS):
    xml, starts = SOURCE_SOLVER.world(**SOURCE_PARAMS)
    addition = "".join(_extra_xml(item) for item in extras)
    xml = xml.replace("</worldbody>", addition + "</worldbody>")
    # The outer absorbers are grandchildren of the monocoque. MuJoCo's
    # automatic parent-child collision exclusion does not cover that pair.
    # Let each rail retract inside its OWN chassis up to the slide limit.
    exclusions = "".join(
        f'<exclude body1="{v.name}" body2="{v.name}.{end}.outer"/>'
        for v in extras
        for end in ("bow", "aft")
    )
    xml = xml.replace("</mujoco>", "<contact>" + exclusions + "</contact></mujoco>")
    merged = {
        **starts,
        **{item.name: (item.x, item.y, item.speed, item.yaw) for item in extras},
    }
    return xml, merged


def _sample(model, data, names, extras):
    row = {}
    extra_names = {item.name for item in extras}
    for name in names:
        body = model.body(name).id
        entry = [
            *data.xpos[body],
            *data.xquat[body],
            *data.joint(name).qvel[:3],
            *data.joint(name).qvel[3:6],
        ]
        if name in CORE:
            entry.extend(
                float(data.joint(name + "." + end).qpos[0]) if name != "bus" else 0.0
                for end in ("bow", "aft")
            )
        elif name in extra_names:
            entry.extend(
                sum(
                    float(data.joint(f"{name}.{end}.{layer}").qpos[0])
                    for layer in ("inner", "outer")
                )
                for end in ("bow", "aft")
            )
        entry.extend(
            float(data.joint(f"{name}.wheel{index}").qpos[0]) for index in range(4)
        )
        entry.append(float(data.xmat[body, 8]))
        row[name] = entry
    return row


def _crush_joints(model, extras):
    joints = []
    for item in extras:
        for end in ("bow", "aft"):
            for layer in ("outer", "inner"):
                name = f"{item.name}.{end}.{layer}"
                joint_id = model.joint(name).id
                joints.append(
                    {
                        "vehicle": item.name,
                        "end": end,
                        "layer": layer,
                        "name": name,
                        "joint_id": joint_id,
                        "qpos": model.jnt_qposadr[joint_id],
                        "dof": model.jnt_dofadr[joint_id],
                        "maximum": float(model.jnt_range[joint_id, 1]),
                    }
                )
    return joints


def _apply_crush_law(data, joints, plastic_set, peak_crush):
    """Apply an irreversible one-dimensional crash-rail constitutive law."""
    data.qfrc_applied[:] = 0.0
    for joint in joints:
        name = joint["name"]
        law = CRUSH_LAW[joint["layer"]]
        qpos = float(data.qpos[joint["qpos"]])
        qvel = float(data.qvel[joint["dof"]])
        peak_crush[name] = max(peak_crush[name], qpos)
        elastic = qpos - plastic_set[name]
        if elastic > law["yield"]:
            plastic_set[name] = min(
                qpos - law["yield"], joint["maximum"] - law["yield"]
            )
            elastic = qpos - plastic_set[name]
        data.qfrc_applied[joint["dof"]] = (
            -law["stiffness"] * elastic - law["damping"] * qvel
        )


def run(duration=9.2, extras=EXTRAS, *, verbose=False):
    xml, starts = world(extras)
    model = mj.MjModel.from_xml_string(xml)
    data = mj.MjData(model)
    all_names = [*CORE, *(item.name for item in extras)]
    for name, (_, _, speed, yaw) in starts.items():
        data.joint(name).qvel[:3] = [-math.sin(yaw) * speed, math.cos(yaw) * speed, 0]
        radius = (
            SOURCE_SOLVER.SPECS[name][5]
            if name in CORE
            else next(item.wheel_radius for item in extras if item.name == name)
        )
        for index in range(4):
            data.joint(f"{name}.wheel{index}").qvel[0] = -speed / radius
    body_class = {model.geom(index).name.split(".")[0] for index in range(model.ngeom)}
    assert body_class.issuperset(all_names)
    geom_owner = [model.geom(index).name.split(".")[0] for index in range(model.ngeom)]
    geom_names = [model.geom(index).name for index in range(model.ngeom)]
    mj.mj_forward(model, data)
    crush_joints = _crush_joints(model, extras)
    plastic_set = {joint["name"]: 0.0 for joint in crush_joints}
    peak_crush = {joint["name"]: 0.0 for joint in crush_joints}
    force = np.zeros(6)
    contacts = {}
    stream = []
    for step in range(round(duration * HZ) + 1):
        t = step * DT
        if step % (HZ // RECORD_RATE) == 0:
            stream.append(_sample(model, data, all_names, extras))
        _apply_crush_law(data, crush_joints, plastic_set, peak_crush)
        mj.mj_step(model, data)
        for index, contact in enumerate(data.contact):
            a, b = contact.geom
            owner_a, owner_b = geom_owner[a], geom_owner[b]
            if owner_a == owner_b:
                continue
            if owner_a == "road" and ".tire" in geom_names[b]:
                continue
            if owner_b == "road" and ".tire" in geom_names[a]:
                continue
            mj.mj_contactForce(model, data, index, force)
            impulse = float(force[0] * DT)
            if impulse < 0.01:
                continue
            pair = tuple(sorted((owner_a, owner_b)))
            key = "-".join(pair)
            group = contacts.setdefault(key, [])
            if not group or t - group[-1]["last"] > 0.09:
                group.append(
                    dict(
                        at=t,
                        last=t,
                        point=list(contact.pos),
                        pair=pair,
                        parts=[geom_names[a], geom_names[b]],
                        impulse=0.0,
                        peak=0.0,
                        depth=0.0,
                    )
                )
            row = group[-1]
            row["impulse"] += impulse
            row["last"] = t
            row["depth"] = max(row["depth"], -float(contact.dist))
            if impulse > row["peak"]:
                row.update(
                    peak=impulse,
                    peak_t=t,
                    peak_p=list(contact.pos),
                    peak_parts=[geom_names[a], geom_names[b]],
                )
        if verbose and step % HZ == 0:
            print(
                t,
                {
                    name: [round(x, 2) for x in stream[-1][name][:3]]
                    for name in all_names
                },
            )
    if (
        any(w.number for w in data.warning)
        or abs(data.time - (duration + DT)) > DT * 1.1
    ):
        raise ArithmeticError(f"unstable solve at {data.time} s")
    events = sorted(
        [
            event
            for group in contacts.values()
            for event in group
            if event["impulse"] > 75
        ],
        key=lambda event: event["at"],
    )
    residual = {
        item.name: {
            end: round(
                sum(
                    plastic_set[f"{item.name}.{end}.{layer}"]
                    for layer in ("inner", "outer")
                ),
                6,
            )
            for end in ("bow", "aft")
        }
        for item in extras
    }
    maximum_crush = {
        item.name: {
            end: round(
                sum(
                    peak_crush[f"{item.name}.{end}.{layer}"]
                    for layer in ("inner", "outer")
                ),
                6,
            )
            for end in ("bow", "aft")
        }
        for item in extras
    }
    return (
        dict(
            engine="MuJoCo " + mj.__version__,
            hz=HZ,
            samples=RECORD_RATE,
            duration=duration,
            params=SOURCE_PARAMS,
            starts=starts,
            extra_specs=[asdict(item) for item in extras],
            mapping={item.name: item.scene_root for item in extras},
            events=events,
            residual_crush_m=residual,
            maximum_crush_m=maximum_crush,
            crush_model={"type": "elastic-perfectly-plastic", **CRUSH_LAW},
            stream=stream,
        ),
        xml,
    )


def summarize(result):
    vehicles = {*CORE, *(item["name"] for item in result["extra_specs"])}
    vehicle_events = [e for e in result["events"] if set(e["pair"]).issubset(vehicles)]
    extra_events = [e for e in vehicle_events if set(e["pair"]) - set(CORE)]
    participants = (
        sorted(set().union(*(e["pair"] for e in extra_events))) if extra_events else []
    )
    return dict(
        vehicle_impacts=len(vehicle_events),
        extra_vehicle_impacts=len(extra_events),
        extra_participants=participants,
        first_extra_impact_s=min((e["at"] for e in extra_events), default=None),
        last_extra_impact_s=max((e["last"] for e in extra_events), default=None),
        total_extra_impulse_ns=round(sum(e["impulse"] for e in extra_events), 3),
        crushed_ends=sum(
            value > 0.015
            for ends in result["residual_crush_m"].values()
            for value in ends.values()
        ),
        maximum_residual_crush_m=max(
            (
                value
                for ends in result["residual_crush_m"].values()
                for value in ends.values()
            ),
            default=0.0,
        ),
    )


def _joint_validation(result, preserved_through=5.39):
    source, _ = SOURCE_SOLVER.run(preserved_through, **SOURCE_PARAMS)
    samples = min(len(source["stream"]), len(result["stream"]))
    position_error = 0.0
    quaternion_error = 0.0
    for index in range(samples):
        for name in CORE:
            reference = np.asarray(source["stream"][index][name])
            combined = np.asarray(result["stream"][index][name])
            position_error = max(
                position_error, float(np.max(np.abs(reference[:3] - combined[:3])))
            )
            quaternion_error = max(
                quaternion_error, float(np.max(np.abs(reference[3:7] - combined[3:7])))
            )
    black_498 = result["stream"][round(4.98 * RECORD_RATE)]["black"]
    names = [*CORE, *(item["name"] for item in result["extra_specs"])]
    return {
        "preserved_through_s": preserved_through,
        "maximum_core_position_error_m": position_error,
        "maximum_core_quaternion_component_error": quaternion_error,
        "source_samples_compared": samples,
        "black_at_4_98_s": {
            "position_m": black_498[:3],
            "quaternion_wxyz": black_498[3:7],
            "local_up_axis_world_z": black_498[19],
        },
        "maximum_absolute_x_m": {
            name: max(abs(row[name][0]) for row in result["stream"]) for name in names
        },
    }


def solve_and_write(duration=9.2):
    start = time.monotonic()
    result, xml = run(duration)
    baseline = summarize(result)
    removed_name = "a1"
    counter_extras = tuple(item for item in EXTRAS if item.name != removed_name)
    counter, counter_xml = run(duration, extras=counter_extras)
    counter_summary = summarize(counter)
    joint_validation = _joint_validation(result)
    report = {
        "baseline": baseline,
        "counterfactual_removed": removed_name,
        "counterfactual": counter_summary,
        "causal_delta": {
            "extra_vehicle_impacts": baseline["extra_vehicle_impacts"]
            - counter_summary["extra_vehicle_impacts"],
            "total_extra_impulse_ns": round(
                baseline["total_extra_impulse_ns"]
                - counter_summary["total_extra_impulse_ns"],
                3,
            ),
            "impulse_reduction_fraction": round(
                1
                - counter_summary["total_extra_impulse_ns"]
                / baseline["total_extra_impulse_ns"],
                6,
            ),
        },
        "joint_validation": joint_validation,
        "wall_seconds": round(time.monotonic() - start, 4),
    }
    LOG.mkdir(parents=True, exist_ok=True)
    (LOG / "pileup.json").write_text(json.dumps(result, indent=2))
    (LOG / "pileup.xml").write_text(xml)
    (LOG / "counter-a1.json").write_text(json.dumps(counter, indent=2))
    (LOG / "counter-a1.xml").write_text(counter_xml)
    (LOG / "joint-validation.json").write_text(json.dumps(joint_validation, indent=2))
    (LOG / "pileup-summary.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--duration", type=float, default=9.2)
    parser.add_argument("--verbose", action="store_true")
    options = parser.parse_args()
    if options.write:
        solve_and_write(options.duration)
    else:
        data, _ = run(options.duration, verbose=options.verbose)
        print(json.dumps(summarize(data), indent=2))

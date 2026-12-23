#!/usr/bin/env python3
"""Full-scene forward replays with roof-only stiffness perturbations."""
from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path
import sys
import tempfile

import numpy as np


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "evidence"
PROGRAMS = ROOT / "research/2026-12-23-spindle/free/programs"
CHOSEN = ROOT / "research/2026-12-23-spindle/free/evidence/chosen.json"


def scene_xml(scene, item):
    velocity, right, height, dx, friction, low, ballast, reinforce = item
    x = .33 - .50 * (velocity - 3.8)
    xml = scene().replace('pos=".33 .2', f'pos="{x} .2')
    xml = xml.replace('5.93 13.4 .135', f'{right} 13.4 {height / 2}')
    xml = xml.replace('.15 5 .135', f'.15 5 {height / 2}')
    xml = xml.replace('<freejoint name="box"/>',
                      f'<freejoint name="box"/><inertial pos="0 0 -{low}" mass="{ballast}" '
                      f'diaginertia="{.83 * ballast} {1.03 * ballast} {.97 * ballast}"/>')
    for old_x in (-1.6, 3.9):
        xml = xml.replace(f'pos="{old_x} 11 .81"', f'pos="{old_x + dx} 11.0 .81"')
    return xml


def write_state(path: Path, data: np.recarray) -> None:
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(data.dtype.names)
        writer.writerows(zip(*(data[name] for name in data.dtype.names)))


def replay(scale: float) -> tuple[np.recarray, np.recarray, dict]:
    sys.path.insert(0, str(PROGRAMS))
    world = importlib.import_module("sheave")
    item = json.loads(CHOSEN.read_text())["active"]["inputs"]
    original_scene = getattr(world, "_forge_original_scene", world.scene)
    world._forge_original_scene = original_scene
    xml = scene_xml(original_scene, item)
    velocity, _, _, _, friction, _, _, reinforce = item
    original_step = world.mj.mj_step
    original_force = world.mj.mj_contactForce
    activated = [False]

    def step(model, data, *args):
        # Apply a roof-only change after the first actual roof/road contact.
        # Before that event, the complete scene remains bit-identical.
        if activated[0]:
            addresses = [model.joint(f"post{pillar}").dofadr[0] for pillar in range(4)]
            data.qfrc_applied[addresses] *= scale
        original_step(model, data, *args)

    def contact_force(model, data, contact_id, result):
        original_force(model, data, contact_id, result)
        contact = data.contact[contact_id]
        names = {model.geom(int(contact.geom1)).name, model.geom(int(contact.geom2)).name}
        if "road" in names and any(name.startswith("rail") for name in names):
            activated[0] = True

    world.mj.mj_step = step
    world.mj.mj_contactForce = contact_force
    with tempfile.TemporaryDirectory() as temporary:
        try:
            world.scene = lambda: xml
            world.E = Path(temporary) / "evidence"
            summary = world.run(0, velocity, friction, 1.0, True, reinforce)
            data = np.genfromtxt(world.E / "states.csv", delimiter=",", names=True).view(np.recarray)
            contacts = np.genfromtxt(world.E / "contacts.csv", delimiter=",", names=True).view(np.recarray)
        finally:
            world.mj.mj_step = original_step
            world.mj.mj_contactForce = original_force
    return data, contacts, summary


def compare(base: np.recarray, candidate: np.recarray) -> dict:
    xyz = np.column_stack([base.x, base.y, base.z])
    other = np.column_stack([candidate.x, candidate.y, candidate.z])
    position = np.linalg.norm(other - xyz, axis=1)
    roll_base = np.unwrap(base.roll); roll_other = np.unwrap(candidate.roll)
    roll = np.degrees(roll_other - roll_base)
    roof = np.column_stack([candidate[f"p{i}"] for i in range(4)])
    base_roof = np.column_stack([base[f"p{i}"] for i in range(4)])
    return {
        "max_position_delta_before_tick_190_m": float(position[:190].max()),
        "max_position_delta_after_tick_190_m": float(position[190:].max()),
        "end_position_delta_m": float(position[-1]),
        "max_roll_delta_after_tick_190_deg": float(np.max(np.abs(roll[190:]))),
        "end_roll_delta_deg": float(roll[-1]),
        "max_plastic_roof_delta_mm": float(np.max(np.abs(roof - base_roof)) * 1000),
        "end_speed_m_per_s": float(candidate.vy[-1]),
        "door_end_mm": float(candidate.door[-1] * 1000),
        "door_peak_to_peak_after_tick_120_mm": float(np.ptp(candidate.door[120:]) * 1000),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    states = {}; summaries = {}
    for scale in (.9, 1.0, 1.1):
        data, contacts, summary = replay(scale)
        key = f"{scale:.1f}"
        states[key] = data; summaries[key] = summary
        write_state(OUT / f"forward-roof-{int(scale * 100):03d}.csv", data)
        write_state(OUT / f"contacts-roof-{int(scale * 100):03d}.csv", contacts)
    baseline = states["1.0"]
    report = {
        "question": "Does a roof-only structural change feed back into the full police-car trajectory?",
        "method": "full Sheave scene replay; roof restorative force scaled from the substep after first roof/road contact; door and pre-contact integration unchanged",
        "summaries": summaries,
        "comparisons_to_100": {key: compare(baseline, value) for key, value in states.items() if key != "1.0"},
        "decision": "feedback exists if post-impact pose changes exceed pre-impact numerical variation; neither perturbation is a calibrated material candidate",
    }
    (OUT / "feedback.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

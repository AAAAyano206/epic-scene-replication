#!/usr/bin/env python3
"""Capture and reproduce the native 1,440 Hz roof return mapping.

The previous Forge experiment drove plasticity from contact normal force.  The
parent solver actually drives it from each roof post's internal spring force
after ``mj_step`` and gates permanent flow with contemporary road contact.
This program records those exact quantities, reproduces the update, and checks
one smooth and one piecewise-differentiable approximation against it.
"""
from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
import torch


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "evidence"
PROGRAMS = ROOT / "research/2026-12-23-spindle/free/programs"
CHOSEN = ROOT / "research/2026-12-23-spindle/free/evidence/chosen.json"
PUBLISHED = ROOT / "research/2026-12-23-spindle/free/evidence/states.csv"
K0 = np.array([1.22, 1.09, 1.26, 1.10]) * 1e6
Y0 = np.array([15.0, 13.0, 16.0, 14.0]) * 1e3
H0 = np.array([82.0, 80.0, 87.0, 86.0]) * 1e3


def configure(world, item):
    velocity, right, height, dx, friction, low, ballast, reinforce = item
    x = .33 - .50 * (velocity - 3.8)
    xml = world.scene().replace('pos=".33 .2', f'pos="{x} .2')
    xml = xml.replace('5.93 13.4 .135', f'{right} 13.4 {height / 2}')
    xml = xml.replace('.15 5 .135', f'.15 5 {height / 2}')
    xml = xml.replace('<freejoint name="box"/>',
                      f'<freejoint name="box"/><inertial pos="0 0 -{low}" mass="{ballast}" '
                      f'diaginertia="{.83 * ballast} {1.03 * ballast} {.97 * ballast}"/>')
    for old_x in (-1.6, 3.9):
        xml = xml.replace(f'pos="{old_x} 11 .81"', f'pos="{old_x + dx} 11.0 .81"')
    return xml, velocity, friction, reinforce


def replay() -> tuple[np.ndarray, np.ndarray, np.recarray, dict]:
    sys.path.insert(0, str(PROGRAMS))
    world = importlib.import_module("sheave")
    chosen = json.loads(CHOSEN.read_text())["active"]
    xml, velocity, friction, reinforce = configure(world, chosen["inputs"])
    qpos = np.zeros((5760, 4), dtype="f8")
    gate = np.zeros((5760, 4), dtype=bool)
    original_step = world.mj.mj_step
    original_force = world.mj.mj_contactForce

    def step(model, data, *args):
        original_step(model, data, *args)
        index = int(np.clip(round(float(data.time) * 1440.0) - 1, 0, 5759))
        for pillar in range(4):
            address = model.joint(f"post{pillar}").qposadr[0]
            qpos[index, pillar] = data.qpos[address]

    def force(model, data, contact_id, result):
        original_force(model, data, contact_id, result)
        contact = data.contact[contact_id]
        names = {model.geom(int(contact.geom1)).name, model.geom(int(contact.geom2)).name}
        rails = [int(name[4:]) for name in names if name.startswith("rail")]
        if "road" in names and len(rails) == 1:
            index = int(np.clip(round(float(data.time) * 1440.0) - 1, 0, 5759))
            gate[index, rails[0]] = True

    world.mj.mj_step = step
    world.mj.mj_contactForce = force
    try:
        with tempfile.TemporaryDirectory() as temporary:
            world.scene = lambda: xml
            world.E = Path(temporary) / "evidence"
            summary = world.run(0, velocity, friction, 1.0, True, reinforce)
            state = np.genfromtxt(world.E / "states.csv", delimiter=",", names=True).view(np.recarray)
    finally:
        world.mj.mj_step = original_step
        world.mj.mj_contactForce = original_force
    expected = {key: chosen[key] for key in summary}
    assert summary == expected, (summary, expected)
    published = np.genfromtxt(PUBLISHED, delimiter=",", names=True).view(np.recarray)
    replay_error = {field: float(np.max(np.abs(state[field] - published[field])))
                    for field in published.dtype.names}
    core = ("x", "y", "z", "qw", "qx", "qy", "qz", "door", "p0", "p1", "p2", "p3", "d0", "d1", "d2", "d3")
    assert max(replay_error[name] for name in core) < 2e-7, sorted(replay_error.items(), key=lambda item: item[1])[-8:]
    summary = dict(summary, replay_max_abs_by_field=replay_error)
    return qpos, gate, state, summary


def native(qpos: np.ndarray, gate: np.ndarray, stiffness=K0, yield_force=Y0,
           hardening=H0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    plastic = np.zeros(4)
    rows, increments, spring = [], [], []
    for position, active in zip(qpos, gate):
        internal = stiffness * (position - plastic)
        change = np.clip(
            (internal - yield_force - hardening * plastic) / (stiffness + hardening),
            0.0, .24 - plastic,
        ) * active
        plastic = plastic + change
        spring.append(internal); increments.append(change); rows.append(plastic.copy())
    return np.array(rows), np.array(increments), np.array(spring)


def approximation(qpos, gate, previous, stiffness, yield_force, hardening, temperature):
    internal = stiffness * (qpos - previous)
    raw = (internal - yield_force - hardening * previous) / (stiffness + hardening)
    if temperature == 0:
        change = torch.clamp(raw, min=0.0)
    else:
        change = torch.nn.functional.softplus(raw / temperature) * temperature
    return torch.minimum(change, .24 - previous) * gate


def fit(qpos: np.ndarray, gate: np.ndarray, exact: np.ndarray, increments: np.ndarray,
        temperature: float) -> tuple[dict, np.ndarray]:
    torch.set_default_dtype(torch.float64)
    q = torch.tensor(qpos)
    g = torch.tensor(gate)
    previous = torch.tensor(np.vstack([np.zeros(4), exact[:-1]]))
    target = torch.tensor(increments)
    active = g & ((target > 0) | (q > previous))
    step_index = torch.arange(5760).unsqueeze(1).expand(-1, 4)
    train = active & (((step_index // 12) % 2) == 0)
    holdout = active & (((step_index // 12) % 2) == 1)
    raw = torch.zeros((3, 4), requires_grad=True)
    optimizer = torch.optim.Adam([raw], lr=.035)

    def params():
        stiffness = torch.tensor(K0) * (.75 + .5 * torch.sigmoid(raw[0]))
        yield_force = torch.tensor(Y0) * (.75 + .5 * torch.sigmoid(raw[1]))
        hardening = torch.tensor(H0) * (.75 + .5 * torch.sigmoid(raw[2]))
        return stiffness, yield_force, hardening

    history = []
    for iteration in range(650):
        optimizer.zero_grad(set_to_none=True)
        predicted = approximation(q, g, previous, *params(), temperature)
        loss = torch.mean(((predicted[train] - target[train]) * 1e6) ** 2)
        loss.backward(); optimizer.step()
        if iteration % 25 == 0 or iteration == 649:
            history.append(float(loss.detach()))
    k, y, h = [item.detach().numpy() for item in params()]
    predicted = approximation(q, g, previous, *params(), temperature).detach().numpy()

    def score(mask):
        error = (predicted[mask] - increments[mask]) * 1e6
        return {"increment_rmse_um": float(np.sqrt(np.mean(error * error))),
                "increment_max_abs_um": float(np.max(np.abs(error))), "samples": int(mask.sum())}
    return {"temperature_m": temperature, "stiffness_N_per_m": k.tolist(),
            "yield_N": y.tolist(), "hardening_N_per_m": h.tolist(),
            "train": score(train.numpy()), "holdout": score(holdout.numpy()),
            "loss_history": history}, predicted


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    qpos, gate, state, summary = replay()
    exact, increment, spring = native(qpos, gate)
    tick_exact = exact.reshape(480, 12, 4)[:, -1]
    target_p = np.column_stack([state[f"p{i}"] for i in range(4)])
    target_d = np.column_stack([state[f"d{i}"] for i in range(4)])
    exact_error = float(np.max(np.abs(tick_exact - target_p)))
    qpos_error = float(np.max(np.abs(qpos.reshape(480, 12, 4)[:, -1] - target_d)))
    assert exact_error < 2e-11 and qpos_error < 2e-11
    smooth, smooth_increment = fit(qpos, gate, exact, increment, 2e-4)
    piecewise, piecewise_increment = fit(qpos, gate, exact, increment, 0.0)
    for record, predicted in ((smooth, smooth_increment), (piecewise, piecewise_increment)):
        accumulated = np.cumsum(predicted, axis=0)
        error_mm = (accumulated - exact) * 1000.0
        record["accumulated_state_rmse_mm"] = float(np.sqrt(np.mean(error_mm * error_mm)))
        record["accumulated_state_max_abs_mm"] = float(np.max(np.abs(error_mm)))

    with (OUT / "substeps.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        fields = ["step", "tick", "sub"]
        for stem in ("q", "gate", "spring", "plastic", "delta", "smooth_delta", "piecewise_delta"):
            fields.extend([f"{stem}{i}" for i in range(4)])
        writer.writerow(fields)
        for step in range(5760):
            writer.writerow([step, step // 12, step % 12, *qpos[step], *gate[step].astype(int),
                             *spring[step], *exact[step], *increment[step],
                             *smooth_increment[step], *piecewise_increment[step]])
    with (OUT / "roof-state-480.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["tick", "door_m", "d0_m", "d1_m", "d2_m", "d3_m",
                         "p0_m", "p1_m", "p2_m", "p3_m"])
        for tick in range(480):
            writer.writerow([tick, state.door[tick], *target_d[tick], *tick_exact[tick]])
    report = {
        "question": "Does the corrected differentiable return map reproduce the native 1440 Hz roof update and expose a path for bidirectional replay?",
        "native_replay": summary,
        "native_formula": "delta_p=clip((k*(q-p)-yield-hard*p)/(k+hard),0,0.24-p)*contact_gate",
        "native_parameters": {"stiffness_N_per_m": K0.tolist(), "yield_N": Y0.tolist(), "hardening_N_per_m": H0.tolist()},
        "agreement": {"plastic_max_abs_m": exact_error, "qpos_max_abs_m": qpos_error},
        "smooth_approximation": smooth,
        "piecewise_differentiable": piecewise,
        "door_invariant": {"plateau_m": float(state.door[120]), "peak_to_peak_after_tick_120_m": float(np.ptp(state.door[120:]))},
        "decision": "corrected state reconstruction passes; material calibration and a visually improved motion remain unproven",
    }
    (OUT / "integration.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Differentiable roof-support surrogate on the frozen four-second Rebar state.

This is deliberately a calibration experiment, not a replacement collision
solver.  It consumes the four pillar loads from Spindle, integrates one smooth
elasto-plastic internal state per pillar, checks gradients against central
differences, and exports a 480-tick candidate cache for a renderer or a later
hard-contact replay.  The left-door state is copied byte-for-byte from the
frozen parent state and never enters the optimizer.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import torch


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "research/2026-12-23-spindle/free/evidence/states.csv"
OUT = HERE / "evidence"
SUBSTEPS = OUT / "roof-loads-1440.csv"
DT = 1.0 / 120.0


def read() -> np.recarray:
    state = np.genfromtxt(SOURCE, delimiter=",", names=True).view(np.recarray)
    assert len(state) == 480 and np.array_equal(state.tick, np.arange(480))
    assert np.ptp(state.door[120:]) == 0
    return state


def unpack(raw: torch.Tensor) -> tuple[torch.Tensor, ...]:
    # Keep the identification inside the range of the original component
    # proxy.  An unconstrained fit to 120 Hz average loads otherwise explains
    # missing 1,440 Hz peaks with a near-zero yield stress.
    stiffness = 0.6e6 + torch.sigmoid(raw[0]) * 1.8e6
    yield_force = 8e3 + torch.sigmoid(raw[1]) * 30e3
    hardening = 40e3 + torch.sigmoid(raw[2]) * 180e3
    flow_rate = torch.sigmoid(raw[3]) * 0.35
    return stiffness, yield_force, hardening, flow_rate


def simulate(raw: torch.Tensor, force: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Smooth return mapping.  All operations remain in the autograd graph."""
    stiffness, yield_force, hardening, flow_rate = unpack(raw)
    plastic = torch.zeros(4, dtype=force.dtype, device=force.device)
    plastic_rows = []
    total_rows = []
    temperature = 650.0
    for load_group in force:
        samples = load_group.unsqueeze(0) if load_group.ndim == 1 else load_group
        # Plastic flow sees every substep before averaging.  Elastic travel uses
        # the interval mean, matching the published 120 Hz state convention.
        excess = torch.mean(torch.nn.functional.softplus(
            (samples - yield_force - hardening * plastic) / temperature
        ) * temperature, dim=0)
        load = torch.mean(samples, dim=0)
        plastic = torch.clamp(
            plastic + flow_rate * excess / (stiffness + hardening), 0.0, 0.24
        )
        total = plastic + load / stiffness
        plastic_rows.append(plastic)
        total_rows.append(total)
    return torch.stack(plastic_rows), torch.stack(total_rows)


def weighted_loss(raw: torch.Tensor, force: torch.Tensor, p: torch.Tensor,
                  d: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
    pp, dd = simulate(raw, force)
    # Millimetres make both terms numerically readable.  The plastic state has
    # twice the weight because it must remain after unloading.
    pe = (pp[mask] - p[mask]) * 1000.0
    de = (dd[mask] - d[mask]) * 1000.0
    return 2.0 * torch.mean(pe * pe) + torch.mean(de * de)


def finite_difference(raw: torch.Tensor, force: torch.Tensor, p: torch.Tensor,
                      d: torch.Tensor, mask: torch.Tensor) -> tuple[np.ndarray, np.ndarray]:
    probe = raw.detach().clone().requires_grad_(True)
    weighted_loss(probe, force, p, d, mask).backward()
    analytic = probe.grad.detach().numpy()
    numeric = []
    step = 1e-4
    for j in range(len(raw)):
        plus = raw.detach().clone(); plus[j] += step
        minus = raw.detach().clone(); minus[j] -= step
        a = weighted_loss(plus, force, p, d, mask)
        b = weighted_loss(minus, force, p, d, mask)
        numeric.append(float((a - b) / (2 * step)))
    return analytic, np.array(numeric)


def optimize(force: torch.Tensor, p: torch.Tensor, d: torch.Tensor,
             mask: torch.Tensor, initial: torch.Tensor, steps: int = 900) -> tuple[torch.Tensor, list[float]]:
    raw = initial.clone().requires_grad_(True)
    optimizer = torch.optim.Adam([raw], lr=0.022)
    history = []
    for step in range(steps):
        optimizer.zero_grad(set_to_none=True)
        loss = weighted_loss(raw, force, p, d, mask)
        loss.backward()
        torch.nn.utils.clip_grad_norm_([raw], 1000.0)
        optimizer.step()
        if step % 25 == 0 or step == steps - 1:
            history.append(float(loss.detach()))
    return raw.detach(), history


def coordinate_search(force: torch.Tensor, p: torch.Tensor, d: torch.Tensor,
                      mask: torch.Tensor, initial: torch.Tensor) -> tuple[torch.Tensor, float]:
    """Equal-purpose no-gradient control, intentionally small and deterministic."""
    generator = np.random.default_rng(20261223)
    best = initial.clone()
    best_loss = float(weighted_loss(best, force, p, d, mask))
    for scale, count in ((0.50, 80), (0.18, 100), (0.06, 120)):
        for _ in range(count):
            trial = best + torch.tensor(generator.normal(0.0, scale, 4), dtype=best.dtype)
            score = float(weighted_loss(trial, force, p, d, mask))
            if score < best_loss:
                best, best_loss = trial, score
    return best, best_loss


def metrics(raw: torch.Tensor, force: torch.Tensor, p: torch.Tensor,
            d: torch.Tensor, mask: torch.Tensor) -> dict[str, float]:
    pp, dd = simulate(raw, force)
    e = (dd[mask] - d[mask]).detach().numpy() * 1000.0
    ep = (pp[mask] - p[mask]).detach().numpy() * 1000.0
    return {
        "total_rmse_mm": float(np.sqrt(np.mean(e * e))),
        "plastic_rmse_mm": float(np.sqrt(np.mean(ep * ep))),
        "max_abs_total_mm": float(np.max(np.abs(e))),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force-rate", choices=("120", "1440"), default="1440")
    arguments = parser.parse_args()
    torch.set_default_dtype(torch.float64)
    state = read()
    if arguments.force_rate == "1440":
        if not SUBSTEPS.exists():
            raise FileNotFoundError("run capture-substeps.py first")
        trace = np.genfromtxt(SUBSTEPS, delimiter=",", names=True)
        assert len(trace) == 5760 and np.array_equal(trace["step"], np.arange(5760))
        force_np = np.column_stack([trace[f"f{i}_N"] for i in range(4)]).reshape(480, 12, 4)
        force_source = "roof-loads-1440.csv: 12 substeps retained per 120 Hz interval"
    else:
        force_np = np.column_stack([state[f"n{i}"] for i in range(4)])
        force_source = "states.csv: 120 Hz average load"
    force = torch.tensor(force_np)
    target_p = torch.tensor(np.column_stack([state[f"p{i}"] for i in range(4)]))
    target_d = torch.tensor(np.maximum(np.column_stack([state[f"d{i}"] for i in range(4)]), 0.0))
    ticks = torch.arange(480)
    active = torch.sum(force, dim=tuple(range(1, force.ndim))) > 500.0
    # Alternating active ticks avoid choosing a single impact as a favourable
    # split while preserving both roof strikes in train and holdout sets.
    train = active & (ticks % 2 == 0)
    holdout = active & (ticks % 2 == 1)
    initial = torch.tensor([-0.9555, -0.8473, -1.0986, -1.2164])

    gradient_raw = initial.clone().requires_grad_(True)
    analytic, numeric = finite_difference(gradient_raw, force, target_p, target_d, train)
    optimized, history = optimize(force, target_p, target_d, train, initial)
    searched, search_loss = coordinate_search(force, target_p, target_d, train, initial)
    pred_p, pred_d = simulate(optimized, force)
    pred_p = pred_p.numpy(); pred_d = pred_d.numpy()

    OUT.mkdir(parents=True, exist_ok=True)
    suffix = arguments.force_rate
    cache = OUT / f"roof-state-{suffix}.csv"
    with cache.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["tick", "door_m", "d0_m", "d1_m", "d2_m", "d3_m",
                         "p0_m", "p1_m", "p2_m", "p3_m", "delta_mean_m"])
        baseline_d = np.column_stack([state[f"d{i}"] for i in range(4)])
        for tick in range(480):
            writer.writerow([tick, state.door[tick], *pred_d[tick], *pred_p[tick],
                             np.mean(pred_d[tick] - baseline_d[tick])])

    source_sha = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    door_sha = hashlib.sha256(np.asarray(state.door, dtype="<f8").tobytes()).hexdigest()
    k, y, h, rate = [float(x) for x in unpack(optimized)]
    report = {
        "question": "Can a differentiable four-pillar surrogate reconstruct the frozen roof response without changing the left-door history?",
        "source": {"path": str(SOURCE.relative_to(ROOT)), "sha256": source_sha, "ticks": 480},
        "force_source": force_source,
        "split": {"train_active_even_ticks": int(train.sum()), "holdout_active_odd_ticks": int(holdout.sum())},
        "gradient_check": {
            "analytic": analytic.tolist(), "central_difference": numeric.tolist(),
            "relative_l2_error": float(np.linalg.norm(analytic - numeric) / max(np.linalg.norm(numeric), 1e-12)),
        },
        "parameters": {"stiffness_N_per_m": k, "yield_N": y, "hardening_N_per_m": h, "flow_rate": rate},
        "baseline": {"train": metrics(initial, force, target_p, target_d, train), "holdout": metrics(initial, force, target_p, target_d, holdout)},
        "autograd": {"train": metrics(optimized, force, target_p, target_d, train), "holdout": metrics(optimized, force, target_p, target_d, holdout), "loss_history": history},
        "coordinate_search": {"train": metrics(searched, force, target_p, target_d, train), "holdout": metrics(searched, force, target_p, target_d, holdout), "objective": search_loss},
        "invariants": {
            "door_sha256": door_sha, "door_plateau_m": float(state.door[120]),
            "door_peak_to_peak_after_tick_120_m": float(np.ptp(state.door[120:])),
            "candidate_does_not_write_rigid_pose": True,
        },
        "decision": "diagnostic-only: replay in the hard-contact solver before using as authoritative motion",
    }
    (OUT / f"calibration-{suffix}.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"gradient_relative_error": report["gradient_check"]["relative_l2_error"],
                      "baseline_holdout": report["baseline"]["holdout"],
                      "autograd_holdout": report["autograd"]["holdout"],
                      "coordinate_holdout": report["coordinate_search"]["holdout"],
                      "parameters": report["parameters"]}, indent=2))


if __name__ == "__main__":
    main()

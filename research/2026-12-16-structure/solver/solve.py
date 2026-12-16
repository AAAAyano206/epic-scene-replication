#!/usr/bin/env python3
"""Explicit corotational elastoplastic truss solver with ground contact."""

from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np

from model import VehicleModel


@dataclass(frozen=True)
class SolverConfig:
    duration: float = 2.6
    time_step: float = 0.00025
    output_fps: float = 240.0
    initial_roll_degrees: float = 62.0
    roll_rate: float = 5.0
    vertical_velocity: float = -5.0
    forward_velocity: float = -9.5
    gravity: float = 9.81
    contact_stiffness: float = 2.0e6
    contact_damping: float = 3.0e4
    friction: float = 0.58
    friction_speed: float = 0.40
    member_damping_ratio: float = 0.018
    ground_y: float = 0.0
    clearance: float = 0.045
    name: str = "nominal"


@dataclass
class SolverResult:
    times: np.ndarray
    positions: np.ndarray
    velocities: np.ndarray
    plastic_strain: np.ndarray
    active: np.ndarray
    contact_force: np.ndarray
    contact_impulse: np.ndarray
    member_force: np.ndarray
    energy: np.ndarray
    events: list[dict[str, float | int | str]]
    rest_lengths: np.ndarray


def _initial_state(model: VehicleModel, config: SolverConfig) -> tuple[np.ndarray, np.ndarray]:
    theta = math.radians(config.initial_roll_degrees)
    cosine, sine = math.cos(theta), math.sin(theta)
    rotation = np.array(((1.0, 0.0, 0.0), (0.0, cosine, -sine), (0.0, sine, cosine)))
    positions = model.nodes @ rotation.T
    positions[:, 1] += config.ground_y + config.clearance - positions[:, 1].min()
    centre = np.average(positions, axis=0, weights=model.mass)
    omega = np.array((config.roll_rate, 0.0, 0.0))
    velocities = np.cross(np.broadcast_to(omega, positions.shape), positions - centre)
    velocities += (config.forward_velocity, config.vertical_velocity, 0.0)
    return positions, velocities


def _forces(
    model: VehicleModel,
    config: SolverConfig,
    positions: np.ndarray,
    velocities: np.ndarray,
    rest_lengths: np.ndarray,
    plastic: np.ndarray,
    accumulated: np.ndarray,
    active: np.ndarray,
    time_step: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    forces = np.zeros_like(positions)
    forces[:, 1] -= model.mass * config.gravity
    ia, ib = model.members.T
    delta = positions[ib] - positions[ia]
    lengths = np.linalg.norm(delta, axis=1)
    direction = delta / np.maximum(lengths[:, None], 1.0e-12)
    strain = (lengths - rest_lengths) / rest_lengths
    trial = model.youngs_modulus * (strain - plastic)
    yield_now = model.yield_stress + model.hardening_modulus * accumulated
    excess = np.maximum(np.abs(trial) - yield_now, 0.0)
    increment = excess / (model.youngs_modulus + model.hardening_modulus)
    increment *= active
    plastic_next = plastic + np.sign(trial) * increment
    accumulated_next = accumulated + increment
    stress = model.youngs_modulus * (strain - plastic_next)

    relative_speed = np.einsum("ij,ij->i", velocities[ib] - velocities[ia], direction)
    reduced_mass = model.mass[ia] * model.mass[ib] / (model.mass[ia] + model.mass[ib])
    stiffness = model.youngs_modulus * model.areas / rest_lengths
    damping = 2.0 * config.member_damping_ratio * np.sqrt(stiffness * reduced_mass)
    axial = (stress * model.areas + damping * relative_speed) * active
    vector = axial[:, None] * direction
    np.add.at(forces, ia, vector)
    np.add.at(forces, ib, -vector)

    # Fracture follows the plastic update.  The current step still transmits a
    # force, then the member is removed for subsequent steps.  This avoids an
    # unphysical energy jump before the threshold is actually reached.
    broken = active & (accumulated_next >= model.fracture_strain)

    penetration = np.maximum(config.ground_y - positions[:, 1], 0.0)
    approach = np.minimum(velocities[:, 1], 0.0)
    normal = np.maximum(config.contact_stiffness * penetration - config.contact_damping * approach, 0.0)
    contact = penetration > 0.0
    normal *= contact
    forces[:, 1] += normal
    horizontal = velocities[:, (0, 2)]
    slip = np.linalg.norm(horizontal, axis=1)
    friction_limit = config.friction * normal
    friction = -horizontal / np.maximum(slip[:, None], config.friction_speed) * friction_limit[:, None]
    forces[:, 0] += friction[:, 0]
    forces[:, 2] += friction[:, 1]
    return forces, plastic_next, accumulated_next, broken, axial, normal


def solve(model: VehicleModel, config: SolverConfig) -> SolverResult:
    if config.time_step <= 0 or config.duration <= 0 or config.output_fps <= 0:
        raise ValueError("time values must be positive")
    positions, velocities = _initial_state(model, config)
    ia, ib = model.members.T
    rest_lengths = np.linalg.norm(model.nodes[ib] - model.nodes[ia], axis=1)
    plastic = np.zeros(len(model.members), np.float64)
    accumulated = np.zeros(len(model.members), np.float64)
    active = np.ones(len(model.members), bool)
    impulse = np.zeros(3, np.float64)
    steps = int(math.ceil(config.duration / config.time_step))
    output_step = max(1, int(round(1.0 / (config.output_fps * config.time_step))))
    samples = steps // output_step + 1

    history_positions = np.empty((samples, len(model.nodes), 3), np.float32)
    history_velocities = np.empty_like(history_positions)
    history_plastic = np.empty((samples, len(model.members)), np.float32)
    history_active = np.empty((samples, len(model.members)), bool)
    history_contact = np.empty((samples, len(model.nodes)), np.float32)
    history_impulse = np.empty((samples, 3), np.float64)
    history_member_force = np.empty((samples, len(model.members)), np.float32)
    history_energy = np.empty((samples, 5), np.float64)
    times = np.empty(samples, np.float64)
    events: list[dict[str, float | int | str]] = []
    sample = 0
    prior_contact = False
    prior_broken = np.zeros(len(model.members), bool)

    # Symplectic Euler remains stable for the selected step below the reported
    # linearized critical step.  It also makes contact impulse accumulation
    # explicit and reproducible.
    for step in range(steps + 1):
        force, plastic, accumulated, broken, member_force, normal = _forces(
            model, config, positions, velocities, rest_lengths, plastic, accumulated, active, config.time_step
        )
        now_contact = bool(np.any(normal > 0.0))
        if now_contact and not prior_contact:
            events.append({"type": "contact-begin", "step": step, "time": step * config.time_step, "nodes": int(np.count_nonzero(normal))})
        if prior_contact and not now_contact:
            events.append({"type": "contact-end", "step": step, "time": step * config.time_step})
        for member in np.flatnonzero(broken & ~prior_broken):
            events.append({"type": "member-fracture", "step": step, "time": step * config.time_step, "member": int(member), "group": model.member_groups[member]})
        prior_broken |= broken
        active[broken] = False
        prior_contact = now_contact

        if step % output_step == 0:
            history_positions[sample] = positions
            history_velocities[sample] = velocities
            history_plastic[sample] = plastic
            history_active[sample] = active
            history_contact[sample] = normal
            history_impulse[sample] = impulse
            history_member_force[sample] = member_force
            kinetic = 0.5 * np.sum(model.mass[:, None] * velocities * velocities)
            elastic_strain = (np.linalg.norm(positions[ib] - positions[ia], axis=1) - rest_lengths) / rest_lengths - plastic
            elastic = 0.5 * np.sum(model.youngs_modulus * model.areas * rest_lengths * elastic_strain**2 * active)
            gravity = np.sum(model.mass * config.gravity * (positions[:, 1] - config.ground_y))
            plastic_work = np.sum(model.yield_stress * model.areas * rest_lengths * accumulated)
            history_energy[sample] = kinetic, elastic, gravity, plastic_work, kinetic + elastic + gravity + plastic_work
            times[sample] = step * config.time_step
            sample += 1
        if step == steps:
            break
        acceleration = force / model.mass[:, None]
        velocities += config.time_step * acceleration
        positions += config.time_step * velocities
        impulse += config.time_step * np.array((force[:, 0].sum(), normal.sum(), force[:, 2].sum()))
        if not np.all(np.isfinite(positions)) or np.max(np.abs(positions)) > 1.0e3:
            raise FloatingPointError(f"diverged at step {step}")

    return SolverResult(
        times=times[:sample], positions=history_positions[:sample], velocities=history_velocities[:sample],
        plastic_strain=history_plastic[:sample], active=history_active[:sample],
        contact_force=history_contact[:sample], contact_impulse=history_impulse[:sample],
        member_force=history_member_force[:sample], energy=history_energy[:sample], events=events,
        rest_lengths=rest_lengths,
    )


def critical_time_step(model: VehicleModel) -> float:
    ia, ib = model.members.T
    length = np.linalg.norm(model.nodes[ib] - model.nodes[ia], axis=1)
    stiffness = model.youngs_modulus * model.areas / length
    effective_mass = model.mass[ia] * model.mass[ib] / (model.mass[ia] + model.mass[ib])
    return float(2.0 * np.sqrt(effective_mass / stiffness).min())


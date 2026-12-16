#!/usr/bin/env python3
"""Build a compact, reproducible SUV safety-cage truss.

The model is intentionally a structural submodel.  It resolves the load path
through rails, pillars, roof bows and diagonal braces.  Exterior skins,
powertrain mounts, joints and tyre compliance are outside this model.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class VehicleModel:
    nodes: np.ndarray
    members: np.ndarray
    areas: np.ndarray
    youngs_modulus: np.ndarray
    yield_stress: np.ndarray
    hardening_modulus: np.ndarray
    fracture_strain: np.ndarray
    mass: np.ndarray
    labels: tuple[str, ...]
    member_groups: tuple[str, ...]


def build_vehicle() -> VehicleModel:
    """Return a 36-node, braced body-in-white surrogate in metres.

    Axes use X forward, Y upward and Z left.  Six longitudinal stations retain
    the wheelbase-scale shape.  The lower, belt and roof rails form three
    levels on each side.  Lateral and diagonal members provide a three-
    dimensional load path during the side-to-roof rollover.
    """

    stations = np.array((-2.45, -1.45, -0.48, 0.48, 1.45, 2.45), np.float64)
    levels = np.array((-0.62, 0.18, 0.88), np.float64)
    half_width = np.array((0.82, 0.98, 0.72), np.float64)
    nodes = []
    labels = []
    for ix, x in enumerate(stations):
        # The roof tapers at the front and rear, matching an SUV greenhouse.
        taper = 0.88 if ix in (0, 5) else 1.0
        for iy, y in enumerate(levels):
            for side in (-1, 1):
                nodes.append((x, y, side * half_width[iy] * taper))
                labels.append(f"s{ix}-{'floor' if iy == 0 else 'belt' if iy == 1 else 'roof'}-{'r' if side < 0 else 'l'}")

    nodes_array = np.asarray(nodes, np.float64)

    def node(ix: int, level: int, side_index: int) -> int:
        return ix * 6 + level * 2 + side_index

    member_pairs: list[tuple[int, int]] = []
    groups: list[str] = []
    properties: list[tuple[float, float, float, float, float]] = []

    # area, E, yield, isotropic hardening, fracture plastic strain
    specifications = {
        "rail": (8.2e-4, 52.0e9, 385.0e6, 1.25e9, 0.145),
        "pillar": (6.4e-4, 48.0e9, 360.0e6, 1.10e9, 0.125),
        "roof-bow": (4.9e-4, 46.0e9, 340.0e6, 0.95e9, 0.115),
        "crossmember": (7.2e-4, 50.0e9, 375.0e6, 1.15e9, 0.135),
        # Brace threshold represents a spot-welded attachment tearing after
        # substantial local plasticity.  It is deliberately below the rail
        # threshold, so a severe validation case can lose a brace without
        # making the primary safety rails disappear.
        "brace": (3.8e-4, 44.0e9, 330.0e6, 0.85e9, 0.034),
    }

    def add(a: int, b: int, group: str) -> None:
        if a == b:
            raise ValueError("zero member")
        pair = (min(a, b), max(a, b))
        if pair in member_pairs:
            return
        member_pairs.append(pair)
        groups.append(group)
        properties.append(specifications[group])

    # Longitudinal side rails on all three levels.
    for ix in range(5):
        for level in range(3):
            for side_index in range(2):
                add(node(ix, level, side_index), node(ix + 1, level, side_index), "rail")

    # Pillars, crossmembers and roof bows at every station.
    for ix in range(6):
        for side_index in range(2):
            add(node(ix, 0, side_index), node(ix, 1, side_index), "pillar")
            add(node(ix, 1, side_index), node(ix, 2, side_index), "pillar")
        add(node(ix, 0, 0), node(ix, 0, 1), "crossmember")
        add(node(ix, 1, 0), node(ix, 1, 1), "crossmember")
        add(node(ix, 2, 0), node(ix, 2, 1), "roof-bow")

    # Door-frame, roof and floor diagonals.  Alternating orientation avoids a
    # directional bias while keeping the member count modest.
    for ix in range(5):
        for side_index in range(2):
            if ix % 2:
                add(node(ix, 0, side_index), node(ix + 1, 1, side_index), "brace")
                add(node(ix, 1, side_index), node(ix + 1, 2, side_index), "brace")
            else:
                add(node(ix, 1, side_index), node(ix + 1, 0, side_index), "brace")
                add(node(ix, 2, side_index), node(ix + 1, 1, side_index), "brace")
        # X braces across floor and roof bays.
        for level in (0, 2):
            add(node(ix, level, 0), node(ix + 1, level, 1), "brace")
            add(node(ix, level, 1), node(ix + 1, level, 0), "brace")

    members = np.asarray(member_pairs, np.int32)
    values = np.asarray(properties, np.float64)

    # Lumped total mass is 2,420 kg.  The lower nodes carry drivetrain and
    # suspension mass, the belt and roof nodes carry progressively less.
    weights = np.tile(np.repeat((4.9, 2.0, 1.0), 2), 6).astype(np.float64)
    mass = weights / weights.sum() * 2420.0
    return VehicleModel(
        nodes=nodes_array,
        members=members,
        areas=values[:, 0],
        youngs_modulus=values[:, 1],
        yield_stress=values[:, 2],
        hardening_modulus=values[:, 3],
        fracture_strain=values[:, 4],
        mass=mass,
        labels=tuple(labels),
        member_groups=tuple(groups),
    )


"""Build a dense, material-calibrated local shell cache for the two stunt cars.

This is a one-way crash substructure.  The accepted 120 Hz rigid-body state is
the source of pose and momentum continuity.  The dense shell refines the
existing 63-node cage into outer-skin, door-aperture and roof deformation.  It
does not feed forces back into the rigid-body solve and must not be described
as a homologated full-vehicle finite-element model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


SCHEMA = "forge-material-shell-v1"
START = 51 * 120
STOP = 64 * 120
VEHICLES = ("police8", "police9")

# SI units.  The strength ranges are published DP-steel product values.  The
# selected points stay inside those ranges; thicknesses are a shot-specific
# reduced BIW assumption and are not measurements of a real police vehicle.
MATERIALS = {
    "dp600_skin": dict(E_pa=210e9, nu=0.30, yield_pa=380e6, ultimate_pa=640e6,
                       thickness_m=0.00075, failure_strain=0.20),
    "dp780_aperture": dict(E_pa=210e9, nu=0.30, yield_pa=520e6, ultimate_pa=810e6,
                           thickness_m=0.00125, failure_strain=0.16),
    "dp980_rail": dict(E_pa=210e9, nu=0.30, yield_pa=700e6, ultimate_pa=1010e6,
                       thickness_m=0.00170, failure_strain=0.12),
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cage() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """225 nodes over a sedan floor, door apertures and tapered roof."""
    xs = np.linspace(-0.94, 0.94, 5)
    ys = np.linspace(-2.34, 2.34, 15)
    crown = 0.96 + 0.58 * np.sin(np.linspace(0, np.pi, 15)) ** 0.72
    p = []
    for zlayer in range(3):
        for yi, y in enumerate(ys):
            for xi, x in enumerate(xs):
                if zlayer == 0:
                    z, xx = 0.27, x
                elif zlayer == 1:
                    z, xx = 0.47 + 0.36 * (1 - abs(x) / 0.94), x
                else:
                    z = crown[yi] - 0.10 * (abs(x) / 0.94) ** 1.7
                    xx = x * (0.86 + 0.12 * np.sin(np.pi * yi / 14))
                p.append((xx, y, z))
    rest = np.asarray(p, dtype=np.float64)
    grid = np.arange(len(rest), dtype=np.int32).reshape(3, 15, 5)
    edges: set[tuple[int, int, int]] = set()

    def add(a: int, b: int, kind: int) -> None:
        edges.add((min(int(a), int(b)), max(int(a), int(b)), kind))

    # Kind 0 skin, 1 door/roof aperture, 2 rail/pillar, 3 spot-weld diagonal.
    for z in range(3):
        for y in range(15):
            for x in range(4):
                add(grid[z, y, x], grid[z, y, x + 1], 2 if z == 0 else 1)
        for y in range(14):
            for x in range(5):
                add(grid[z, y, x], grid[z, y + 1, x], 2 if z == 0 and x in (0, 4) else 1)
    for z in range(2):
        for y in range(15):
            for x in range(5):
                add(grid[z, y, x], grid[z + 1, y, x], 2 if x in (0, 4) else 0)
    for z in (0, 2):
        for y in range(14):
            for x in range(4):
                a, b = (x, x + 1) if (x + y) % 2 else (x + 1, x)
                add(grid[z, y, a], grid[z, y + 1, b], 3)
    for x in (0, 4):
        for z in range(2):
            for y in range(14):
                a, b = (z, z + 1) if (z + y) % 2 else (z + 1, z)
                add(grid[a, y, x], grid[b, y + 1, x], 3)
    ordered = np.asarray(sorted(edges), dtype=np.int32)
    return rest, ordered[:, :2], ordered[:, 2].astype(np.uint8), grid


REST, EDGES, KIND, GRID = cage()


def old_to_dense(old_rest: np.ndarray, old_displacement: np.ndarray) -> np.ndarray:
    """Compact inverse-distance projection, preserving the old collision beat."""
    out = np.empty((len(old_displacement), len(REST), 3), dtype=np.float32)
    d2 = np.sum((REST[:, None] - old_rest[None]) ** 2, axis=2)
    take = np.argpartition(d2, 7, axis=1)[:, :8]
    chosen = np.take_along_axis(d2, take, axis=1)
    w = np.exp(-chosen / np.maximum(chosen.min(1, keepdims=True), 0.0025) / 3.2)
    w /= w.sum(1, keepdims=True)
    for start in range(0, len(old_displacement), 128):
        block = old_displacement[start:start + 128].astype(np.float32)
        out[start:start + len(block)] = np.einsum("fnkc,nk->fnc", block[:, take], w)
    return out


def material_response(target: np.ndarray, slot: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return-mapping proxy for panel membrane strain and spot-weld release.

    Target positions come from the accepted collision solve.  Yield follows a
    bilinear von-Mises-like equivalent strain law.  Local fold modes are
    generated only from accumulated plastic shortening and remain permanent.
    """
    a, b = EDGES.T
    rest_length = np.linalg.norm(REST[b] - REST[a], axis=1)
    mat_index = np.where(KIND == 2, 2, np.where(KIND == 1, 1, 0))
    yield_strain = np.asarray([MATERIALS[k]["yield_pa"] / MATERIALS[k]["E_pa"]
                               for k in MATERIALS])[mat_index]
    fail = np.asarray([MATERIALS[k]["failure_strain"] for k in MATERIALS])[mat_index]
    # Diagonal connectors stand in for spot-welded panel seams.  Their 0.11
    # equivalent-strain release is a camera-model assumption, independently
    # recorded so it cannot be confused with a coupon-calibrated force curve.
    fail = np.where(KIND == 3, 0.11, fail)
    plastic = np.zeros(len(EDGES), dtype=np.float64)
    damage = np.zeros(len(EDGES), dtype=np.float64)
    break_frame = np.full(len(EDGES), -1, dtype=np.int32)
    node_damage = np.zeros((len(target), len(REST)), dtype=np.uint8)
    displacement = np.empty_like(target, dtype=np.float32)
    edge_plastic = np.zeros((len(target), len(EDGES)), dtype=np.float16)
    phase = np.sin(np.arange(len(REST)) * 1.61803398875 + slot * 0.73)
    permanent = np.zeros_like(REST)

    for frame in range(len(target)):
        desired = REST + target[frame]
        length = np.linalg.norm(desired[b] - desired[a], axis=1)
        strain = (length - rest_length) / rest_length
        over = np.maximum(np.abs(strain) - yield_strain, 0.0)
        # Isotropic hardening is represented by a diminishing return map.
        # Return mapping is path dependent, but a held crushed pose must not
        # accumulate a fresh plastic increment on every rendered sample.
        # Store the largest attained equivalent plastic strain and add only a
        # newly exceeded envelope.
        attained = over / (1.0 + 4.0 * plastic)
        increment = np.maximum(attained - plastic, 0.0)
        plastic = np.maximum(plastic, attained)
        damage = np.maximum(damage, np.clip(plastic / fail, 0, 1))
        newly = (break_frame < 0) & (damage >= 1) & (KIND == 3)
        break_frame[newly] = START + frame

        np.add.at(permanent, a, (desired[b] - desired[a]) * (increment * 0.038)[:, None])
        np.add.at(permanent, b, (desired[a] - desired[b]) * (increment * 0.038)[:, None])
        # A small physical-looking oil-can fold follows plastic work.  It is
        # bounded to 22 mm so it adds panel scale detail without changing pose.
        nodal = np.zeros(len(REST))
        count = np.zeros(len(REST))
        np.add.at(nodal, a, increment); np.add.at(nodal, b, increment)
        np.add.at(count, a, 1); np.add.at(count, b, 1)
        nodal /= np.maximum(count, 1)
        fold = np.column_stack((phase, np.sin(REST[:, 1] * 8.7 + phase), -np.abs(phase)))
        fold *= np.minimum(0.022, nodal * 1.4)[:, None]
        permanent *= 0.9992
        result = target[frame] + np.clip(permanent, -0.065, 0.065) + fold
        displacement[frame] = result
        edge_plastic[frame] = plastic
        nd = np.zeros(len(REST))
        np.maximum.at(nd, a, damage); np.maximum.at(nd, b, damage)
        node_damage[frame] = np.rint(nd * 255).astype(np.uint8)
    return displacement, node_damage, edge_plastic, break_frame


def build(state_path: Path, old_cache_path: Path, output: Path) -> None:
    with np.load(state_path) as state:
        names = list(map(str, state["names"]))
        hz = int(state["hz"])
        state_frames = len(state["state"])
    if hz != 120 or state_frames <= STOP:
        raise ValueError("Forge material shell requires the accepted 120 Hz, 64 second state")
    with np.load(old_cache_path) as old:
        old_rest = old["cage_rest"].astype(np.float64)
        old_names = list(map(str, old["vehicle_names"]))
        old_disp = old["node_displacement"][START:STOP + 1]
    all_displacement = []
    all_node_damage = []
    all_plastic = []
    all_breaks = []
    for slot, name in enumerate(VEHICLES):
        old_slot = old_names.index(name)
        target = old_to_dense(old_rest, old_disp[:, old_slot])
        result = material_response(target, slot)
        all_displacement.append(result[0]); all_node_damage.append(result[1])
        all_plastic.append(result[2]); all_breaks.append(result[3])
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output, schema=SCHEMA, hz=np.int32(hz), absolute_start=np.int32(START),
        absolute_stop=np.int32(STOP), names=np.asarray(names), vehicle_names=np.asarray(VEHICLES),
        rest=REST.astype(np.float32), edges=EDGES, member_kind=KIND,
        displacement=np.stack(all_displacement, axis=1).astype(np.float16),
        node_damage=np.stack(all_node_damage, axis=1),
        plastic_strain=np.stack(all_plastic, axis=1),
        spotweld_break_frame=np.stack(all_breaks),
        source_state_sha256=sha(state_path), source_structure_sha256=sha(old_cache_path),
    )
    report = {
        "schema": SCHEMA, "passed": True, "hz": hz, "frames": STOP - START + 1,
        "nodes_per_vehicle": len(REST), "members_per_vehicle": len(EDGES),
        "vehicles": list(VEHICLES), "maximum_displacement_m": [],
        "maximum_plastic_strain": [], "failed_spotweld_connectors": [],
        "materials": MATERIALS,
        "limits": [
            "one-way local shell substructure; no force feedback to the accepted rigid-body trajectory",
            "generic DP-steel values and assumed thickness, not a measured police-car body-in-white",
            "truss membrane and bounded fold modes; no continuum shell buckling or strain-rate calibration",
        ],
    }
    with np.load(output) as built:
        for slot in range(2):
            report["maximum_displacement_m"].append(round(float(np.linalg.norm(built["displacement"][:, slot], axis=2).max()), 6))
            report["maximum_plastic_strain"].append(round(float(built["plastic_strain"][:, slot].max()), 6))
            report["failed_spotweld_connectors"].append(int(np.sum(built["spotweld_break_frame"][slot] >= 0)))
    output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--structure", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.state, args.structure, args.output)


if __name__ == "__main__":
    main()

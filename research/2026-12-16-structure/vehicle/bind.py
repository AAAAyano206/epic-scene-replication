#!/usr/bin/env python3
"""Bind the high-resolution surface to solved structural nodes.

The script does not invent deformation as a function of time.  Every vertex
displacement is a weighted interpolation of solved node displacement.  The
weights are computed once in the undeformed vehicle coordinate system.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def repository_path(path: Path) -> str:
    """Return a stable repository-relative path for receipts."""
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(ROOT))
    except ValueError:
        return str(path)


def find_key(data: np.lib.npyio.NpzFile, candidates: tuple[str, ...]) -> str:
    for key in candidates:
        if key in data:
            return key
    raise KeyError(f"expected one of {candidates}, got {data.files}")


def build_weights(vertices: np.ndarray, nodes: np.ndarray, count: int = 8) -> tuple[np.ndarray, np.ndarray]:
    if count > len(nodes):
        count = len(nodes)
    distance, index = cKDTree(nodes).query(vertices, k=count, workers=1)
    if count == 1:
        distance = distance[:, None]
        index = index[:, None]
    weight = 1.0 / np.maximum(distance, 0.035) ** 2
    weight /= weight.sum(axis=1, keepdims=True)
    return index.astype(np.int32), weight.astype(np.float32)


def bind(surface_path: Path, solver_path: Path, output: Path, weights_output: Path) -> dict[str, object]:
    surface = np.load(surface_path)
    solve = np.load(solver_path)
    rest_key = find_key(solve, ("structure_nodes_rest", "nodes_rest"))
    xyz_key = find_key(solve, ("structure_nodes_xyz", "nodes_xyz"))
    rest = np.asarray(solve[rest_key], np.float32)
    solved = np.asarray(solve[xyz_key], np.float32)
    if solved.ndim != 3 or solved.shape[1:] != rest.shape:
        raise ValueError(f"solved nodes have shape {solved.shape}, rest is {rest.shape}")
    vertices = np.asarray(surface["vertices"], np.float32)
    index, weight = build_weights(vertices, rest)
    # Separate large rigid motion from structural residual. Interpolating a
    # 180-degree rotation as independent translations collapses the shell;
    # applying the solver's body matrix first preserves volume and leaves only
    # plastic/elasto-dynamic residuals for sparse surface interpolation.
    displacement = solved - rest[None, ...]
    binding_mode = "solved-node-displacement"
    residual = displacement
    deformed = vertices[None, ...] + np.einsum("vk,fvkj->fvj", weight, displacement[:, index, :], optimize=True)
    if "structure_body_matrix" in solve:
        body_matrix = np.asarray(solve["structure_body_matrix"], np.float32)
        if body_matrix.shape != (len(solved), 4, 4):
            raise ValueError("structure_body_matrix must be [frame,4,4]")
        rest_h = np.c_[rest, np.ones(len(rest), np.float32)]
        vertex_h = np.c_[vertices, np.ones(len(vertices), np.float32)]
        rigid_nodes = np.einsum("fij,vj->fvi", body_matrix[:, :3], rest_h, optimize=True)
        rigid_surface = np.einsum("fij,vj->fvi", body_matrix[:, :3], vertex_h, optimize=True)
        residual = solved - rigid_nodes
        deformed = rigid_surface + np.einsum("vk,fvkj->fvj", weight, residual[:, index, :], optimize=True)
        binding_mode = "rigid-body-matrix-plus-solved-structural-residual"
    # Wheels are separate rigid assemblies.  If the solver exports their
    # transforms, use them directly instead of smearing body deformation over
    # the tire and brake geometry.
    wheel_frames = None
    wheel_mapping: dict[str, int] = {}
    if "wheel_matrix" in solve:
        matrix = np.asarray(solve["wheel_matrix"], np.float32)
        names = surface["part_name"]
        roles = surface["part_role"]
        vertex_part = surface["vertex_part"]
        wheel_part = [
            i
            for i, current_role in enumerate(roles.tolist())
            if current_role == "wheel" and "steering" not in str(names[i]).lower()
        ]
        if matrix.ndim != 4 or matrix.shape[-2:] != (4, 4):
            raise ValueError("wheel_matrix must be [frame,wheel,4,4]")
        wheel_frames = int(matrix.shape[0])
        centres = np.asarray(solve.get("wheel_centres_rest", np.empty((0, 3))), np.float32)
        for part_id in wheel_part:
            selected = np.flatnonzero(vertex_part == part_id)
            if not len(selected):
                continue
            if centres.shape == (matrix.shape[1], 3):
                centroid = vertices[selected].mean(axis=0)
                match = int(np.linalg.norm(centres - centroid, axis=1).argmin())
            else:
                token = str(names[part_id]).lower()
                # Structure wheel order is RL, RR, FL, FR in project axes.
                match = next((value for suffix, value in (("_rl", 0), ("_rr", 1), ("_fl", 2), ("_fr", 3)) if suffix in token), None)
            if match is None or match >= matrix.shape[1]:
                continue
            local = np.c_[vertices[selected], np.ones(len(selected), np.float32)]
            deformed[:, selected] = np.einsum("fij,vj->fvi", matrix[:, match, :3], local, optimize=True)
            wheel_mapping[str(names[part_id])] = match
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output,
        vertices=deformed.astype(np.float32),
        triangles=surface["triangles"],
        vertex_part=surface["vertex_part"],
        triangle_part=surface["triangle_part"],
        part_name=surface["part_name"],
        part_role=surface["part_role"],
        vertex_zone=surface["vertex_zone"] if "vertex_zone" in surface else np.asarray([], "U1"),
        triangle_zone=surface["triangle_zone"] if "triangle_zone" in surface else np.asarray([], "U1"),
        triangle_material=surface["triangle_material"] if "triangle_material" in surface else np.asarray([], "U1"),
        source_solver=np.asarray(repository_path(solver_path)),
    )
    np.savez_compressed(weights_output, node_index=index, node_weight=weight, nodes_rest=rest)
    result = {
        "frames": int(len(solved)),
        "vertices": int(len(vertices)),
        "structural_nodes": int(len(rest)),
        "supports_per_vertex": int(index.shape[1]),
        "binding_mode": binding_mode,
        "wheel_frames": wheel_frames,
        "wheel_part_to_matrix": wheel_mapping,
        "source_solver": repository_path(solver_path),
        "maximum_solved_node_displacement_m": float(np.linalg.norm(displacement, axis=2).max()),
        "maximum_structural_residual_m": float(np.linalg.norm(residual, axis=2).max()),
        "maximum_surface_displacement_m": float(np.linalg.norm(deformed - vertices[None, ...], axis=2).max()),
    }
    output.with_suffix(".json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("solver", type=Path)
    parser.add_argument("--surface", type=Path, default=HERE / "outputs/canonical-mesh.npz")
    parser.add_argument("--output", type=Path, default=HERE / "outputs/deformed-surface.npz")
    parser.add_argument("--weights", type=Path, default=HERE / "outputs/structure-weights.npz")
    args = parser.parse_args()
    print(json.dumps(bind(args.surface, args.solver, args.output, args.weights), indent=2))


if __name__ == "__main__":
    main()

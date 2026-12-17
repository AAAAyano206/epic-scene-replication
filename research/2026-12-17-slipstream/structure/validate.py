#!/usr/bin/env python3
"""Validate coupled cage, laminated retention and thick Voronoi glass."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


def laminated_crack_boundary_margin(
    laminated_vertices: np.ndarray,
    crack_segments: np.ndarray,
) -> float:
    """Return the smallest inward 2-D edge distance across both window quads."""
    minimum = float("inf")
    perimeter_order = np.asarray((0, 1, 3, 2))
    for frame in range(len(laminated_vertices)):
        for panel in range(2):
            centreline = 0.5 * (
                laminated_vertices[frame, panel, :4]
                + laminated_vertices[frame, panel, 4:]
            )
            quad = centreline[perimeter_order].astype(np.float64)
            origin = quad[0]
            axis_u = quad[1] - origin
            axis_u /= max(float(np.linalg.norm(axis_u)), 1.0e-12)
            normal = np.cross(quad[1] - origin, quad[3] - origin)
            normal /= max(float(np.linalg.norm(normal)), 1.0e-12)
            axis_v = np.cross(normal, axis_u)
            quad_2d = np.column_stack(((quad - origin) @ axis_u, (quad - origin) @ axis_v))
            points = crack_segments[frame, panel].reshape(-1, 3).astype(np.float64)
            points_2d = np.column_stack(((points - origin) @ axis_u, (points - origin) @ axis_v))
            area_twice = np.sum(
                quad_2d[:, 0] * np.roll(quad_2d[:, 1], -1)
                - quad_2d[:, 1] * np.roll(quad_2d[:, 0], -1)
            )
            orientation = 1.0 if area_twice >= 0.0 else -1.0
            for edge_index in range(4):
                first = quad_2d[edge_index]
                edge = quad_2d[(edge_index + 1) % 4] - first
                edge_length = max(float(np.linalg.norm(edge)), 1.0e-12)
                relative = points_2d - first
                signed_distance = orientation * (
                    edge[0] * relative[:, 1] - edge[1] * relative[:, 0]
                ) / edge_length
                minimum = min(minimum, float(signed_distance.min()))
    return minimum


def validate(dense_path: Path, manifest_path: Path) -> dict[str, object]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    replacement = manifest["glass"]["asset_replacement"]
    assert len(replacement["remove_part_ids"]) == 6
    assert len(replacement["keep_part_ids"]) == 12
    assert replacement["removed_vertices"] == 216
    assert replacement["retained_vertices"] == 2736
    with np.load(dense_path, allow_pickle=False) as dense:
        frames = int(dense["frames"])
        fps = int(dense["fps"])
        assert (frames, fps) == (2150, 120)
        assert dense["cage_rest_local"].shape == (225, 3)
        assert dense["cage_edges"].shape == (560, 2)
        assert dense["cage_local"].shape == (frames, 225, 3)
        assert np.allclose(
            dense["cage_local"] - dense["cage_rest_local"][None, :, :],
            dense["cage_displacement_local"],
            atol=2.0e-5,
        )
        assert dense["cage_edge_broken"].shape == (frames, 560)
        assert np.all(np.diff(dense["cage_edge_broken"], axis=0) >= 0)
        assert np.all(np.diff(dense["cage_damage"], axis=0) >= -1.0e-6)

        assert dense["laminated_vertices_world"].shape == (frames, 2, 8, 3)
        assert dense["laminated_crack_segments_world"].shape == (frames, 2, 96, 2, 3)
        assert dense["laminated_crack_uv"].shape == (2, 96, 2, 2)
        assert np.all(dense["laminated_retained"] == 1)
        assert np.all(np.diff(dense["laminated_crack_alpha"], axis=0) >= -1.0e-6)
        assert np.all(np.diff(dense["laminated_delamination"], axis=0) >= -1.0e-6)
        crack_uv = dense["laminated_crack_uv"].astype(np.float64)
        crack_uv_margin = float(np.minimum(crack_uv, 1.0 - crack_uv).min())
        assert crack_uv_margin >= 0.0
        pane_corners = 0.5 * (
            dense["laminated_vertices_world"][:, :, :4].astype(np.float64)
            + dense["laminated_vertices_world"][:, :, 4:].astype(np.float64)
        )
        u_value = crack_uv[None, ..., 0, None]
        v_value = crack_uv[None, ..., 1, None]
        reconstructed_cracks = (
            (1.0 - u_value) * (1.0 - v_value) * pane_corners[:, :, None, None, 0]
            + u_value * (1.0 - v_value) * pane_corners[:, :, None, None, 1]
            + (1.0 - u_value) * v_value * pane_corners[:, :, None, None, 2]
            + u_value * v_value * pane_corners[:, :, None, None, 3]
        )
        maximum_crack_surface_error = float(np.linalg.norm(
            reconstructed_cracks - dense["laminated_crack_segments_world"],
            axis=-1,
        ).max())
        assert maximum_crack_surface_error <= 5.0e-5, maximum_crack_surface_error
        crack_boundary_margin = laminated_crack_boundary_margin(
            dense["laminated_vertices_world"],
            dense["laminated_crack_segments_world"],
        )
        assert crack_boundary_margin >= -1.0e-4, crack_boundary_margin

        piece_count = len(dense["side_piece_vertex_count"])
        assert piece_count == 320
        assert dense["side_piece_vertices_world"].shape == (frames, piece_count, 16, 3)
        assert dense["side_piece_panel"].shape == (piece_count,)
        assert set(dense["side_piece_panel"].tolist()) == {2, 3, 4, 5}
        assert np.all(np.bincount(dense["side_piece_panel"], minlength=6)[2:] == 80)

        micro_parent = dense["micro_parent"]
        micro_count = len(micro_parent)
        assert micro_count == piece_count * 104
        assert dense["micro_face"].shape == (micro_count,)
        assert dense["micro_barycentric"].shape == (micro_count, 3, 3)
        assert dense["micro_breakup_delay"].shape == (micro_count,)
        assert dense["micro_velocity_world"].shape == (micro_count, 3)
        assert dense["micro_spin_axis_world"].shape == (micro_count, 3)
        assert dense["micro_spin_rate"].shape == (micro_count,)
        assert dense["micro_glint"].shape == (micro_count,)
        assert micro_parent.min() == 0 and micro_parent.max() == piece_count - 1
        assert np.array_equal(np.bincount(micro_parent, minlength=piece_count), np.full(piece_count, 104))
        assert int(dense["micro_breakup_delay"].min()) == 0
        assert int(dense["micro_breakup_delay"].max()) == 17
        assert set(np.unique(dense["micro_glint"]).tolist()) == {0, 1}
        assert np.allclose(dense["micro_barycentric"].sum(axis=2), 1.0, atol=2.0e-3)
        axis_length = np.linalg.norm(dense["micro_spin_axis_world"], axis=1)
        assert np.allclose(axis_length, 1.0, atol=2.0e-5)
        state = dense["side_piece_state"]
        holes = dense["side_aperture_hole"]
        release_frame = dense["side_piece_release_frame"]
        assert np.array_equal(holes, (state == 2).astype(np.uint8))
        assert np.all(np.diff(state, axis=0) >= 0)
        assert np.all(np.diff(dense["side_piece_crack"], axis=0) >= -1.0e-6)
        for piece, release in enumerate(release_frame):
            if release < 0:
                assert not np.any(state[:, piece] == 2)
            else:
                assert not np.any(state[:release, piece] == 2)
                assert np.all(state[release:, piece] == 2)

        vertices = dense["side_piece_vertices_world"]
        vertex_count = dense["side_piece_vertex_count"]
        faces = dense["side_piece_faces"]
        face_count = dense["side_piece_face_count"]
        thickness_min = float("inf")
        thickness_max = 0.0
        released_minimum_z = float("inf")
        final_released_centroid_z: list[float] = []
        for piece, count_value in enumerate(vertex_count):
            count = int(count_value)
            assert count >= 6 and count <= 16 and count % 2 == 0
            count_2d = count // 2
            piece_faces = faces[piece, : int(face_count[piece])]
            assert piece_faces.min() >= 0 and piece_faces.max() < count
            thickness = np.linalg.norm(
                vertices[:, piece, :count_2d] - vertices[:, piece, count_2d:count],
                axis=2,
            )
            thickness_min = min(thickness_min, float(thickness.min()))
            thickness_max = max(thickness_max, float(thickness.max()))
            released_frames = np.flatnonzero(state[:, piece] == 2)
            if len(released_frames):
                released_minimum_z = min(
                    released_minimum_z,
                    float(vertices[released_frames, piece, :count, 2].min()),
                )
                final_released_centroid_z.append(float(vertices[-1, piece, :count, 2].mean()))
        assert 0.0032 <= thickness_min <= thickness_max <= 0.0060
        assert released_minimum_z >= -1.0e-4
        assert final_released_centroid_z and max(final_released_centroid_z) < 0.20

        component = dense["component_state"]
        assert np.all(np.diff(component, axis=0) >= 0)
        for key in dense.files:
            assert np.all(np.isfinite(dense[key])), key

        result: dict[str, object] = {
            "passed": True,
            "frames": frames,
            "fps": fps,
            "cage_source": manifest["inputs"]["cage_source"],
            "finite_arrays": len(dense.files),
            "coupled_cage_not_reapplied": True,
            "laminated_panels_retained": 2,
            "laminated_crack_uv_within_bounds": True,
            "minimum_laminated_crack_uv_margin": crack_uv_margin,
            "maximum_laminated_crack_surface_error_m": maximum_crack_surface_error,
            "minimum_laminated_crack_boundary_margin_m": crack_boundary_margin,
            "side_panels": 4,
            "side_pieces": piece_count,
            "render_micro_fragments": micro_count,
            "released_render_micro_fragments": int(np.count_nonzero(release_frame[micro_parent] >= 0)),
            "micro_breakup_delay_range_frames": [
                int(dense["micro_breakup_delay"].min()),
                int(dense["micro_breakup_delay"].max()),
            ],
            "released_side_pieces": int(np.count_nonzero(release_frame >= 0)),
            "retained_side_pieces": int(np.count_nonzero(release_frame < 0)),
            "minimum_piece_thickness_m": thickness_min,
            "maximum_piece_thickness_m": thickness_max,
            "minimum_released_vertex_height_m": released_minimum_z,
            "maximum_final_released_centroid_height_m": max(final_released_centroid_z),
            "hole_identity_exact": True,
            "monotonic_release": True,
            "asset_glass_replaced_parts": replacement["remove_part_ids"],
            "asset_mirror_glass_retained_parts": replacement["keep_part_ids"],
        }
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dense", type=Path, default=HERE / "glass-120hz.npz")
    parser.add_argument("--manifest", type=Path, default=HERE / "manifest.json")
    parser.add_argument("--report", type=Path, default=HERE / "validation.json")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    report = validate(arguments.dense, arguments.manifest)
    arguments.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))

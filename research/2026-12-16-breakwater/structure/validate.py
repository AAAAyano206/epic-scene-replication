#!/usr/bin/env python3
"""Validate coupled cage, laminated retention and thick Voronoi glass."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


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
        assert np.all(dense["laminated_retained"] == 1)
        assert np.all(np.diff(dense["laminated_crack_alpha"], axis=0) >= -1.0e-6)
        assert np.all(np.diff(dense["laminated_delamination"], axis=0) >= -1.0e-6)

        piece_count = len(dense["side_piece_vertex_count"])
        assert piece_count == 320
        assert dense["side_piece_vertices_world"].shape == (frames, piece_count, 16, 3)
        assert dense["side_piece_panel"].shape == (piece_count,)
        assert set(dense["side_piece_panel"].tolist()) == {2, 3, 4, 5}
        assert np.all(np.bincount(dense["side_piece_panel"], minlength=6)[2:] == 80)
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
            "side_panels": 4,
            "side_pieces": piece_count,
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

#!/usr/bin/env python3
"""Draw V15 glass timing, secondary breakup, and aperture diagnostics."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
import numpy as np


HERE = Path(__file__).resolve().parent
PANEL_NAMES = ("left front", "left rear", "right front", "right rear")


def render(dense_path: Path, output_path: Path) -> None:
    with np.load(dense_path, allow_pickle=False) as dense:
        fps = int(dense["fps"])
        frames = int(dense["frames"])
        time = np.arange(frames) / fps
        crack_count = np.count_nonzero(dense["laminated_crack_alpha"] > 0.02, axis=(1, 2))
        released = np.count_nonzero(dense["side_piece_state"] == 2, axis=1)
        micro_parent = dense["micro_parent"]
        release_frame = dense["side_piece_release_frame"][micro_parent]
        micro_release = release_frame + dense["micro_breakup_delay"]
        fine = np.asarray([np.count_nonzero((micro_release >= 0) & (micro_release <= frame)) for frame in range(frames)])
        broken = np.count_nonzero(dense["cage_edge_broken"], axis=1)
        state = dense["side_piece_state"][-1]
        rest = dense["side_piece_rest_local"]
        faces = dense["side_piece_faces"]
        vertex_count = dense["side_piece_vertex_count"]
        panel = dense["side_piece_panel"]
        micro_face = dense["micro_face"]
        micro_barycentric = dense["micro_barycentric"].astype(np.float32)

    micro_face_vertices = faces[micro_parent, micro_face]
    micro_base = rest[micro_parent[:, None], micro_face_vertices]
    micro_vertices = np.einsum(
        "nvi,nic->nvc",
        micro_barycentric,
        micro_base,
        optimize=True,
    )
    micro_centres = micro_vertices.mean(axis=1)

    figure = plt.figure(figsize=(13.2, 8.3), constrained_layout=True)
    grid = figure.add_gridspec(2, 4, height_ratios=(1.0, 1.15))
    timeline = figure.add_subplot(grid[0, :])
    timeline.plot(time, crack_count, label="visible laminated crack segments", linewidth=1.25)
    timeline.plot(time, released, label="released side-window pieces", linewidth=1.25)
    timeline.plot(time, fine / 104.0, label="fine fragments / 104", linewidth=1.1)
    timeline.plot(time, broken, label="broken cage edges", linewidth=1.25)
    timeline.set_xlim(0.0, time[-1])
    timeline.set_xlabel("seconds")
    timeline.set_ylabel("count")
    timeline.set_title("V15 staggered tempered-glass breakup on the coupled cage")
    timeline.grid(alpha=0.18)
    timeline.legend(loc="upper left")

    for plot_index, panel_index in enumerate(range(2, 6)):
        axis = figure.add_subplot(grid[1, plot_index])
        ids = np.flatnonzero(panel == panel_index)
        for piece in ids:
            count = int(vertex_count[piece]) // 2
            polygon = rest[piece, :count]
            coordinates = np.stack((polygon[:, 1], polygon[:, 2]), axis=1)
            is_released = state[piece] == 2
            axis.add_patch(
                Polygon(
                    coordinates,
                    closed=True,
                    facecolor="#f4f1ed" if is_released else "#6ca6b8",
                    edgecolor="#c9968e" if is_released else "#244b59",
                    linewidth=0.18 if is_released else 0.8,
                )
            )
        released_micro = (panel[micro_parent] == panel_index) & (state[micro_parent] == 2)
        points = micro_centres[released_micro]
        axis.scatter(
            points[:, 1],
            points[:, 2],
            s=0.22,
            c="#55150d",
            alpha=0.38,
            linewidths=0.0,
            rasterized=True,
        )
        axis.autoscale_view()
        axis.set_aspect("equal", adjustable="box")
        axis.set_title(PANEL_NAMES[plot_index])
        axis.set_xlabel("local y, m")
        if plot_index == 0:
            axis.set_ylabel("local z, m")
        axis.grid(alpha=0.15)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=150)
    plt.close(figure)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dense", type=Path, default=HERE / "glass-120hz.npz")
    parser.add_argument("--output", type=Path, default=HERE / "review.png")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    render(arguments.dense, arguments.output)

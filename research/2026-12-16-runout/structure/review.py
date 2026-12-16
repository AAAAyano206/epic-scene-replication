#!/usr/bin/env python3
"""Render a compact timing diagnostic for the V13 damage track."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


HERE = Path(__file__).resolve().parent
PANEL_NAMES = ("windscreen", "rear window", "left window", "right window")
ZONE_NAMES = ("general", "right front", "left front", "roof/pillars", "left sill", "front")


def render(dense_path: Path, physics_events_path: Path, output_path: Path) -> None:
    events = json.loads(physics_events_path.read_text(encoding="utf-8"))["events"]
    with np.load(dense_path, allow_pickle=False) as dense:
        fps = int(dense["fps"])
        frames = int(dense["frames"])
        time = np.arange(frames) / fps
        displacement = np.linalg.norm(dense["cage_displacement_local"], axis=2).max(axis=1)
        plastic = np.linalg.norm(dense["cage_plastic_local"], axis=2).max(axis=1)
        cracks = dense["glass_crack"]
        released_glass = np.count_nonzero(dense["glass_shard_released"], axis=1)
        released_components = np.count_nonzero(dense["component_state"] == 2, axis=1)
        zones = dense["cage_zone"]
        final_plastic = np.linalg.norm(dense["cage_plastic_local"][-1], axis=1)
        zone_final = np.asarray(
            [final_plastic[zones == index].max(initial=0.0) for index in range(len(ZONE_NAMES))]
        )

    figure, axes = plt.subplots(3, 1, figsize=(13.2, 9.2), constrained_layout=True)
    axes[0].plot(time, displacement, label="maximum total displacement", linewidth=1.25)
    axes[0].plot(time, plastic, label="maximum permanent set", linewidth=1.25)
    axes[0].set_ylabel("metres")
    axes[0].set_title("V13 black SUV structure track, 120 Hz")
    axes[0].legend(loc="upper left")

    for index, label in enumerate(PANEL_NAMES):
        axes[1].plot(time, cracks[:, index], label=label, linewidth=1.1)
    axes[1].set_ylim(-0.02, 1.03)
    axes[1].set_ylabel("crack state")
    axes[1].legend(loc="lower right", ncol=2)

    axes[2].bar(np.arange(len(ZONE_NAMES)), zone_final, color="#4169a1", alpha=0.86)
    axes[2].set_xticks(np.arange(len(ZONE_NAMES)), ZONE_NAMES)
    axes[2].set_ylabel("final permanent set, m")
    axes[2].set_xlabel("damage zone")
    release_axis = axes[2].twinx()
    release_axis.step(time, released_glass, where="post", color="#b74436", label="released glass")
    release_axis.step(time, released_components, where="post", color="#ce8c2b", label="detached components")
    release_axis.set_ylabel("released item count")
    release_axis.legend(loc="upper right")

    labelled = {
        "yellow_side": "side squeeze",
        "barrier_left_front": "divider nose",
        "ground_side": "side landing",
        "ground_roof": "roof impact",
        "rest": "rest",
    }
    for row in events:
        label = labelled.get(row["type"])
        if label is None:
            continue
        x = int(row["sample"]) / fps
        for axis in axes[:2]:
            axis.axvline(x, color="#333333", alpha=0.24, linewidth=0.8)
        axes[0].annotate(label, (x, axes[0].get_ylim()[1]), xytext=(2, -4), textcoords="offset points", rotation=90, va="top", fontsize=8)

    for axis in axes[:2]:
        axis.grid(alpha=0.18)
        axis.set_xlim(0.0, time[-1])
    axes[2].grid(axis="y", alpha=0.18)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=150)
    plt.close(figure)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dense", type=Path, default=HERE / "damage-120hz.npz")
    parser.add_argument("--physics-events", type=Path, default=HERE.parent / "physics/events.json")
    parser.add_argument("--output", type=Path, default=HERE / "review.png")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    render(arguments.dense, arguments.physics_events, arguments.output)

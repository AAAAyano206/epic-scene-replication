#!/usr/bin/env python3
"""Draw a static top-view and force/crush diagnostic from the exported state."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "shot-087-contact.json"
OUTPUT = ROOT / "shot-087-contact-diagnostic.png"


def rectangle(position: np.ndarray, yaw: float, half_width: float, rear: float, front: float) -> np.ndarray:
    local = np.array(((-half_width, rear), (half_width, rear), (half_width, front), (-half_width, front)))
    c, s = np.cos(yaw), np.sin(yaw)
    rotation = np.array(((c, -s), (s, c)))
    return local @ rotation.T + position


def main() -> None:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    frames = data["frames"]
    time = np.array([frame["time_s"] for frame in frames])
    bx = np.array([frame["vehicles"]["black_square_suv"]["position_m"]["x"] for frame in frames])
    by = np.array([frame["vehicles"]["black_square_suv"]["position_m"]["y"] for frame in frames])
    yx = np.array([frame["vehicles"]["yellow_low_sports_car"]["position_m"]["x"] for frame in frames])
    yy = np.array([frame["vehicles"]["yellow_low_sports_car"]["position_m"]["y"] for frame in frames])
    force = np.array([frame["contact"]["normal_force_n"] for frame in frames]) / 1000.0
    elastic = np.array([frame["contact"]["elastic_crush_m"] for frame in frames]) * 1000.0
    plastic = np.array([frame["contact"]["permanent_crush_m"]["total"] for frame in frames]) * 1000.0
    byaw = np.array([frame["vehicles"]["black_square_suv"]["yaw_rad"] for frame in frames])
    yyaw = np.array([frame["vehicles"]["yellow_low_sports_car"]["yaw_rad"] for frame in frames])
    blat = np.array([frame["vehicles"]["black_square_suv"]["lateral_speed_mps"] for frame in frames])
    ylat = np.array([frame["vehicles"]["yellow_low_sports_car"]["lateral_speed_mps"] for frame in frames])

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9), constrained_layout=True)
    ax = axes[0, 0]
    # Remove the shared forward translation so the contact geometry remains
    # readable at equal scale across the 160 m shot.
    ax.plot(bx, by - yy, color="#161616", lw=2.2, label="black SUV CG")
    ax.plot(yx, np.zeros_like(yy), color="#d8a500", lw=2.2, label="yellow sports CG")
    keyframes = (0, 24, 28, 32, 37, 48, 96, 157)
    for index in keyframes:
        for vehicle, color, dims in (
            ("black_square_suv", "#30343b", (1.03, -2.20, 2.34)),
            ("yellow_low_sports_car", "#efc31a", (0.95, -2.12, 2.18)),
        ):
            v = frames[index]["vehicles"][vehicle]
            pos = np.array((v["position_m"]["x"], v["position_m"]["y"] - yy[index]))
            poly = rectangle(pos, v["yaw_rad"], *dims)
            ax.add_patch(Polygon(poly, closed=True, facecolor=color, edgecolor="white", alpha=0.32))
        ax.text(bx[index], by[index] - yy[index], str(index), fontsize=7)
    ax.set_title("Relative top view: solved bodies (shared forward travel removed)")
    ax.set_xlabel("world X / m (image right)")
    ax.set_ylabel("Y relative to yellow CG / m")
    ax.axis("equal")
    ax.grid(alpha=0.25)
    ax.legend()

    ax = axes[0, 1]
    ax.plot(time, force, color="#c43b2f", label="normal force / kN")
    ax.axvline(24 / 24, color="#777", ls="--", lw=1, label="target vicinity: frame 24")
    ax.set_xlabel("time / s")
    ax.set_ylabel("force / kN")
    ax.set_title("Compliant contact (24 fps samples)")
    ax.grid(alpha=0.25)
    ax.legend()

    ax = axes[1, 0]
    ax.plot(time, elastic, label="elastic crush / mm")
    ax.plot(time, plastic, label="permanent crush / mm")
    ax.set_xlabel("time / s")
    ax.set_ylabel("crush / mm")
    ax.set_title("Equivalent series crush member")
    ax.grid(alpha=0.25)
    ax.legend()

    ax = axes[1, 1]
    ax.plot(time, np.degrees(byaw), color="#161616", label="black yaw / deg")
    ax.plot(time, np.degrees(yyaw), color="#d8a500", label="yellow yaw / deg")
    ax.plot(time, blat, color="#444", ls="--", label="black lateral / m/s")
    ax.plot(time, ylat, color="#d8a500", ls="--", label="yellow lateral / m/s")
    ax.set_xlabel("time / s")
    ax.set_title("Yaw and lateral response")
    ax.grid(alpha=0.25)
    ax.legend(ncol=2, fontsize=8)
    fig.suptitle("Shot 087 planar contact previsualisation — not a certified crash model", fontsize=14)
    fig.savefig(OUTPUT, dpi=160)
    print(OUTPUT)


if __name__ == "__main__":
    main()


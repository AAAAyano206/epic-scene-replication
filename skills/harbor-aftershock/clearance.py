"""Check editable scene at every frame for unintended contacts with scripted cars.

A screening test with oriented boxes, deliberately using the larger SUV dimensions
for every background sedan. Crash vehicles are tested against all other cars but
their intended mutual contacts belong to the dynamics pass.
"""

from itertools import combinations
import json
import bpy
import numpy as np
from core import OUT, LOG
from sequence import COUNT
from build import SIZES as original_sizes

SIZES = {**original_sizes, "red": (2.258, 4.534, 1.236), "amber": (2.14, 4.7, 1.31)}


def gap(c, v, z, i, j):
    # Separating axis test. Project each half-box onto the 15 candidate axes.
    cross = np.cross(v[i, :, None, :], v[j, None, :, :]).reshape(9, 3)
    axes = np.vstack((v[i], v[j], cross))
    lens = np.linalg.norm(axes, axis=1)
    axes = axes[lens > 1e-6] / lens[lens > 1e-6, None]
    projection = np.abs(axes @ (c[i] - c[j]))
    for n in (i, j):
        projection -= np.abs(axes @ v[n].T) @ z[n]
    return float(projection.max())


def apply(s):
    objects = sorted(
        [
            o
            for o in s.objects
            if not o.parent
            and o.name.startswith(("Drive.", "Approach.", "Queue.", "Idle."))
        ],
        key=lambda o: o.name,
    )
    names = [o.name for o in objects]
    count = len(objects)
    assert count == 64, names
    sizes = (
        np.array(
            [SIZES.get(o.name.removeprefix("Drive."), SIZES["black"]) for o in objects]
        )
        / 2
    )
    dynamic = {f"Drive.{k}" for k in ("black", "silver", "amber", "bus")}
    pairs = np.asarray(
        [
            (i, j)
            for i, j in combinations(range(count), 2)
            if names[i] not in dynamic or names[j] not in dynamic
        ]
    )
    i, j = pairs.T
    radius = np.linalg.norm(sizes, axis=1)
    overlaps = {}
    for f in range(COUNT):
        s.frame_set(f + 1)
        transforms = np.array([np.array(o.matrix_world) for o in objects])
        v = transforms[:, :3, :3].transpose(0, 2, 1)
        assert np.allclose(np.linalg.norm(v, axis=2), 1, atol=1e-4)
        c = transforms[:, :3, 3] + v[:, 2, :] * sizes[:, 2, None]
        nearby = np.linalg.norm(c[i] - c[j], axis=1) < radius[i] + radius[j]
        for a, b in pairs[nearby]:
            separation = gap(c, v, sizes, a, b)
            if separation < -0.00001:
                overlaps.setdefault(names[a] + " / " + names[b], []).append(
                    [f, round(-separation, 4)]
                )
    report = dict(
        frames=COUNT,
        traffic_roots=count,
        pairs_per_frame=len(pairs),
        tests=COUNT * len(pairs),
        excluded_pairs="6 mutual contact pairs within solver group only",
        method="oriented bounding boxes with SUV envelopes for extras; no interframe inference or mesh assertion",
        flagged=overlaps,
    )
    (LOG / "traffic.json").write_text(json.dumps(report, indent=2))
    print(count, report["tests"], len(overlaps))
    for pair, data in overlaps.items():
        print(pair, len(data), data[0], data[-1], max(data, key=lambda item: item[1]))

    assert not overlaps, "findings in logs/traffic.json"
    return report


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=str(OUT / "aftershock.blend"))
    apply(bpy.context.scene)

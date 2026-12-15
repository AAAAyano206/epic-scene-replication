"""Screen the assembled scene. Joint pairs go to the mesh/contact report."""

import argparse
from itertools import combinations
import numpy as np
import bpy
from bpy_extras.object_utils import world_to_camera_view
from reel import OUT, LOG, COUNT, Take, frame, sha, write, shot
from clearance import gap, SIZES
from panel_check import triangles, measure
from mathutils import Vector


def screen(s, take):
    roots = sorted(
        [
            o
            for o in s.objects
            if not o.parent
            and o.name.startswith(("Drive.", "Approach.", "Queue.", "Idle."))
        ],
        key=lambda o: o.name,
    )
    names = [o.name for o in roots]
    sizes = dict(SIZES)
    sizes.update(
        {
            k: [v[t] for t in ("width", "length", "height")]
            for k, v in take.specs.items()
        }
    )
    ext = (
        np.array([sizes.get(n.removeprefix("Drive."), sizes["black"]) for n in names])
        / 2
    )
    joint = {"Drive." + k for k in take.tracks}
    pairs = np.array(
        [
            (i, j)
            for i, j in combinations(range(len(roots)), 2)
            if not {names[i], names[j]} <= joint
        ]
    )
    i, j = pairs.T
    radius = np.linalg.norm(ext, axis=1)
    flags = {}
    outside = {}
    intrude = {}
    drift = {k: 0 for k in take.tracks}
    for f in range(COUNT):
        s.frame_set(f + 1)
        assert s.camera.name.endswith("/ " + shot(f))
        m = np.array([np.array(o.matrix_world) for o in roots])
        v = m[:, :3, :3].transpose(0, 2, 1)
        c = m[:, :3, 3] + v[:, 2, :] * ext[:, 2, None]
        near = np.linalg.norm(c[i] - c[j], axis=1) < radius[i] + radius[j]
        for a, b in pairs[near]:
            sep = gap(c, v, ext, a, b)
            if sep < -0.00001:
                flags.setdefault(names[a] + " / " + names[b], []).append(
                    [f, round(-sep, 4)]
                )
        eye = np.array(s.camera.matrix_world.translation)
        local = np.abs(np.einsum("ijk,ik->ij", v, c - eye))
        for a in np.flatnonzero(np.all(local < ext, axis=1)):
            intrude.setdefault(names[a], []).append(f)
        for k in take.tracks:
            ix = names.index("Drive." + k)
            if f >= 307 or k in take.specs:
                drift[k] = max(
                    drift[k], float(np.linalg.norm(m[ix, :2, 3] - take.paths[k][f, :2]))
                )
        if shot(f) in (
            "hunt",
            "gap",
            "choice",
            "crush",
            "closing",
            "shunt",
            "pivot",
            "roof",
            "bounce",
            "slide",
            "crossfire",
            "aftermath",
        ):
            co = world_to_camera_view(
                s, s.camera, Vector(c[names.index("Drive.black")])
            )
            if co.z < 0 or not (0 < co.x < 1 and 0 < co.y < 1):
                outside.setdefault(shot(f), []).append(f)
    return dict(
        frame_count=COUNT,
        roots=len(roots),
        tests=len(pairs) * COUNT,
        pairs=len(pairs),
        excluded="45 mutual pairs of ten joint-solver cars",
        flagged=flags,
        eye_inside=intrude,
        black_center_out=outside,
        solver_xy_max_error_m=drift,
    )


def contacts(s, take):
    tests = {}
    for event in take.events:
        if not set(event["pair"]) <= set(take.tracks) or event["impulse"] < 1400:
            continue
        a, b = event["pair"]
        for t in ("at", "peak_t", "last"):
            f = round(frame(event[t]))
            key = f"{f:03d}/{a}/{b}"
            if key in tests:
                continue
            s.frame_set(f + 1)
            graph = bpy.context.evaluated_depsgraph_get()
            left = triangles(s.objects["Drive." + a], graph)
            right = triangles(s.objects["Drive." + b], graph)
            tests[key] = measure(left, right)
    return dict(
        sampled=len(tests),
        flags=sum(bool(x) for x in tests.values()),
        contact_pairs=tests,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scene")
    parser.add_argument("--mesh", action="store_true")
    a = parser.parse_args()
    src = OUT / (a.scene + ".blend")
    bpy.ops.wm.open_mainfile(filepath=str(src))
    s = bpy.context.scene
    take = Take()
    output = (contacts if a.mesh else screen)(s, take)
    output["source"] = sha(src)
    write(LOG / (a.scene + ("-contacts" if a.mesh else "-clearance") + ".json"), output)
    print(str(output)[:500], flush=True)

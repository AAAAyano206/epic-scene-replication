"""Inspect sampled actor geometry and the optical frame, independent of the 64-car box tests."""

from core import LOG, OUT, sha, write
from sequence import SIM, screen, COUNT
from panel_check import measure, triangles
import bpy
import numpy as np
from collections import defaultdict
from selection import timeline


def audit():
    plan = timeline()
    contacts = defaultdict(set)
    for e in SIM["events"]:
        if "road" in e["pair"]:
            continue
        start, peak, end = [round(screen(e[k]) * 24) for k in ("at", "peak_t", "last")]
        for i in {start - 1, start, peak, peak + 1, (peak + end) // 2, end, end + 1}:
            if 0 <= i < COUNT:
                contacts[i].add(tuple(e["pair"]))
    rows = []
    framing = []
    for take in sorted({v["take"] for v in plan.values()}):
        info = next(v for v in plan.values() if v["take"] == take)
        file = OUT / (take + ".blend")
        assert sha(file) == info["sha"]
        bpy.ops.wm.open_mainfile(filepath=str(file))
        s = bpy.context.scene
        for i in sorted(set(contacts) | set(range(55, 77)) | set(range(317, 351))):
            if plan[i]["take"] != take:
                continue
            s.frame_set(i + 1)
            deps = bpy.context.evaluated_depsgraph_get()
            groups = {
                k: triangles(bpy.data.objects["Drive." + k], deps)
                for k in set().union(*contacts.get(i, ()))
            }
            for a, b in sorted(contacts.get(i, ())):
                hits = measure(groups[a], groups[b])
                rows.append(dict(frame=i, actors=[a, b], intersections=hits))
            if (55 <= i < 77) or (317 <= i < 351):
                obj = bpy.data.objects["Drive.black.body"].evaluated_get(deps)
                vertices = np.empty(len(obj.data.vertices) * 3, dtype="f")
                obj.data.vertices.foreach_get("co", vertices)
                camera = s.camera
                mat = np.array(
                    camera.calc_matrix_camera(deps, x=1280, y=576)
                    @ camera.matrix_world.inverted()
                    @ obj.matrix_world
                )
                proj = vertices.reshape(-1, 3) @ mat[:, :3].T + mat[:, 3]
                assert min(proj[:, 3]) > 0
                uv = 0.5 + 0.5 * proj[:, :2] / proj[:, 3, None]
                lo = uv.min(0)
                hi = uv.max(0)
                framing.append(
                    dict(
                        frame=i,
                        shot=camera.name.split("/")[-1].strip(),
                        border_margin_px=[
                            round(x, 1)
                            for x in (
                                lo[0] * 1280,
                                (1 - hi[0]) * 1280,
                                lo[1] * 576,
                                (1 - hi[1]) * 576,
                            )
                        ],
                    )
                )
    report = dict(
        sampled_pairs=len(rows),
        overlap_flags=sum(bool(r["intersections"]) for r in rows),
        samples=rows,
        framing=framing,
        margin_px={
            k: min(min(r["border_margin_px"]) for r in framing if r["shot"] == k)
            for k in ("hunt", "blockade")
        },
        limits="Actual evaluated mesh triangles around intended vehicle contacts. Top five overlapping part pairs, no claim of contact depth or inter-frame continuity. Camera test covers black body vertices only at frame centers, with no occlusion test.",
    )
    write(LOG / "contacts.json", report)
    print({k: v for k, v in report.items() if k not in ["samples", "framing"]})


if __name__ == "__main__":
    audit()

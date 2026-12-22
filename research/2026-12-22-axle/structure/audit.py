#!/usr/bin/env python3
"""Measure the final contact-locked mesh without rendering new delivery pixels."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys

import moderngl as gl
import numpy as np


scene_build = sys.modules.get("__main__")
if scene_build is None or not hasattr(scene_build, "prepare_project"):
    raise RuntimeError("run with: python render.py --audit")

SOURCE = Path(__file__).resolve().parent
HERE = Path(os.environ.get("AXLE_OUTPUT_DIR", SOURCE)).resolve()
ROOT = scene_build.ROOT
SCRATCH = Path(os.environ.get("AXLE_SCRATCH", ROOT / ".runtime/axle-structure")).resolve()
SILVER = ROOT / "research/2026-12-21-silverprint"
RIVET = ROOT / ".runtime/rivet"
RATCHET = ROOT / ".runtime/ratchet"
HIT = 6433 * 5
FRAMES = [81, *range(165, 261)]


def matrix(program: gl.Program, name: str, value: np.ndarray) -> None:
    if name in program:
        program[name].write(np.ascontiguousarray(value.T, "f4").tobytes())


def parameter(program: gl.Program, name: str, value) -> None:
    if name in program:
        program[name].value = value


def main() -> None:
    scene_build.prepare_runtime()
    project = scene_build.prepare_project()
    source = (project / "stage/camera.vert").read_text()
    source = source.replace(
        "out vec3 w,n,local,base;",
        "out vec3 w,n,local,base;\nout vec3 auditPanel,auditWorld;",
    )
    source = source.replace(" w=ori*p+centre;", " auditPanel=p; w=ori*p+centre;")
    source = source.replace(" n=normalize(ori*v);", " auditWorld=w; n=normalize(ori*v);")
    context = gl.create_standalone_context(require=330)
    context.simple_framebuffer((2, 2)).use()
    program = context.program(vertex_shader=source, varyings=["auditPanel", "auditWorld"])

    mesh = np.load(RIVET / "taurus/all.npz", allow_pickle=False)["mesh"]
    compact = np.ascontiguousarray(mesh[:, [0, 1, 2, *range(6, mesh.shape[1])]])
    unique = np.unique(compact, axis=0, return_index=True)[1]
    vertices = mesh[unique].astype("f4")
    vertex = context.buffer(vertices.tobytes())
    array = context.vertex_array(
        program,
        [(vertex, "3f 12x 2f 1f 3f 4f", "pos", "tex", "indexM", "pigment", "structure")],
        skip_errors=True,
    )
    output = context.buffer(reserve=len(vertices) * 24)
    cell = context.texture3d((24, 52, 18), 3, dtype="f2")
    cell.filter = (gl.LINEAR, gl.LINEAR)
    cell.use(17)
    program["cellField"] = 17
    program["deflect"] = True
    program["type"] = 2
    matrix(program, "vp", np.eye(4))

    world = np.load(RIVET / "path.npz", allow_pickle=False)
    dz = np.loadtxt(SILVER / "landing/dz.tsv", skiprows=1)[:, 1]
    new_state = np.load(scene_build.STRUCTURE_PATH, allow_pickle=False)["state"]
    old_state = np.load(RIVET / "structure.npz", allow_pickle=False)["state"]
    new_cache = np.load(scene_build.CACHE_PATH, allow_pickle=False)["offset"]
    old_cache = np.load(RATCHET / "lock/buckle-locked.npz", allow_pickle=False)["offset"]
    material = vertices[:, 8].astype(int)
    paint = np.isin(material, (0, 1, 2)) & (vertices[:, 2] > .4)
    roof = np.isin(material, (0, 1, 3)) & (vertices[:, 2] >= .58) & (vertices[:, 1] > -1.95) & (vertices[:, 1] < 1.2)
    left = (
        (vertices[:, 0] < -.08) & (vertices[:, 1] > -2.05) & (vertices[:, 1] < 1.35)
        & (vertices[:, 2] > -.55) & (vertices[:, 2] < .58)
        & np.isin(material, (0, 1)) & (vertices[:, 12:14].max(axis=1) < .02)
    )
    if not (paint.any() and roof.any() and left.any()):
        raise AssertionError((paint.sum(), roof.sum(), left.sum()))

    def evaluate(frame: int, state: np.ndarray, cache: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        position = world["pos"][HIT + frame].copy()
        position[3, 2] += dz[frame]
        rotation = world["rot"][HIT + frame]
        cell.write(cache[frame].astype("f2").tobytes())
        cell.use(17)
        matrix(program, "ori", rotation[3])
        values = {
            "time": frame / 120,
            "structureLeft": tuple(state[frame, 0]),
            "structureRight": tuple(state[frame, 1]),
            "centre": tuple(position[3]),
            "spin": float(world["spin"][HIT + frame, 3]),
            "sidewear": float(world["wear"][HIT + frame]),
            "crush": tuple(world["crush"][HIT + frame]),
            "damage": float(world["damage"][HIT + frame]),
            "vaultbox": tuple([*position[2, :2], *rotation[2, 0, :2]]),
        }
        for name, value in values.items():
            parameter(program, name, value)
        array.transform(output, mode=gl.POINTS)
        transformed = np.frombuffer(output.read(), "f4").reshape(-1, 6)
        panel, final = transformed[:, :3].copy(), transformed[:, 3:].copy()
        pre_contact = panel @ rotation[3].T + position[3]
        return panel, pre_contact, final

    if "--footprint" in sys.argv:
        sys.path.insert(0, str(SOURCE.parent / "edit"))
        from road import record
        record(evaluate, new_state, new_cache, left, paint, HIT, np.load(RIVET / "camera.npz"))
        return
    baseline_left = evaluate(81, new_state, new_cache)[0][left]
    old_support = np.loadtxt(SILVER / "ground/support.tsv", skiprows=1)
    support_by_frame = {int(row[0]): row for row in old_support}
    rows = []
    for frame in FRAMES[1:]:
        old_panel, old_pre, old_final = evaluate(frame, old_state, old_cache)
        new_panel, new_pre, new_final = evaluate(frame, new_state, new_cache)
        previous = support_by_frame[frame]
        rows.append([
            frame, frame / 120,
            new_pre[:, 2].min(), new_final[:, 2].min(),
            new_pre[paint, 2].min(), new_final[paint, 2].min(),
            previous[1], previous[6],
            new_final[:, 2].min() - previous[1],
            new_final[paint, 2].min() - previous[6],
            np.linalg.norm(new_panel[roof] - old_panel[roof], axis=1).max(),
            np.linalg.norm(new_panel[left] - baseline_left, axis=1).max(),
        ])
    data = np.asarray(rows)
    header = (
        "frame\ttime_s\tnew_preclamp_min_z_m\tnew_final_min_z_m\t"
        "new_preclamp_top_paint_min_z_m\tnew_final_top_paint_min_z_m\t"
        "old_final_min_z_m\told_final_top_paint_min_z_m\t"
        "final_min_delta_m\ttop_paint_delta_m\t"
        "maximum_roof_local_difference_from_old_m\tmaximum_left_door_drift_from_frame81_m"
    )
    np.savetxt(HERE / "support-audit.tsv", data, delimiter="\t", fmt=["%d", *["%.8f"] * 11], header=header, comments="")

    def first_at_or_below(column: int, threshold: float) -> int | None:
        found = data[data[:, column] <= threshold]
        return int(found[0, 0]) if len(found) else None

    solve_path = HERE / "solve.json"
    gate_frame = json.loads(solve_path.read_text())["first_response_frame"] if solve_path.exists() else 211
    before_gate = data[data[:, 0] < gate_frame]
    report = {
        "schema": "axle-final-mesh-contact-audit-v1",
        "frames": [165, 260],
        "vertices": int(len(vertices)),
        "roof_vertices": int(roof.sum()),
        "left_door_vertices": int(left.sum()),
        "gate_frame": gate_frame,
        "first_final_any_vertex_at_or_below_5mm": first_at_or_below(3, .005),
        "first_final_top_paint_at_or_below_5mm": first_at_or_below(5, .005),
        "minimum_final_z_before_gate_m": float(before_gate[:, 3].min()),
        "minimum_final_top_paint_z_before_gate_m": float(before_gate[:, 5].min()),
        "minimum_preclamp_z_m": float(data[:, 2].min()),
        "minimum_preclamp_top_paint_z_m": float(data[:, 4].min()),
        "minimum_final_z_m": float(data[:, 3].min()),
        "minimum_final_top_paint_z_m": float(data[:, 5].min()),
        "maximum_final_min_difference_from_old_m": float(np.abs(data[:, 8]).max()),
        "maximum_top_paint_difference_from_old_m": float(np.abs(data[:, 9]).max()),
        "maximum_roof_local_difference_from_old_m": float(data[:, 10].max()),
        "maximum_left_door_drift_from_frame81_m": float(data[:, 11].max()),
        "maximum_left_door_drift_after_gate_m": float(data[data[:, 0] >= gate_frame, 11].max()),
        "final_mesh_penetrates_ground": bool(data[:, 3].min() < 0),
        "note": "preclamp is the transformed panel before the inherited smooth pavement limiter; final is the rendered vertex position",
    }
    (HERE / "support-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    context.release()


if __name__ == "__main__":
    main()

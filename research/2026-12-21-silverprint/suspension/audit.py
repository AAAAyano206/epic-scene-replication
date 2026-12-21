#!/usr/bin/env python3
"""Read final shader wheel positions and test them against translated curb boxes."""

from __future__ import annotations

import json
from pathlib import Path

import moderngl as gl
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RIVET = ROOT / ".runtime/rivet"
RATCHET = ROOT / ".runtime/ratchet"
SHADER = ROOT / ".runtime/silverprint/suspension/project-root/stage/camera.vert"
HIT = 6433 * 5
SECTIONS = ((6.0, 9.2), (9.2, 12.4), (12.4, 13.5))


def matrix(program: gl.Program, name: str, value: np.ndarray) -> None:
    if name in program:
        program[name].write(np.ascontiguousarray(value.T, "f4").tobytes())


def parameter(program: gl.Program, name: str, value) -> None:
    if name in program:
        program[name].value = value


def main() -> None:
    source = SHADER.read_text()
    source = source.replace(
        "out vec3 w,n,local,base;",
        "out vec3 w,n,local,base;\nout vec3 auditPanel,auditWorld;",
    )
    source = source.replace(" w=ori*p+centre;", " auditPanel=p; w=ori*p+centre;")
    source = source.replace(" n=normalize(ori*v);", " auditWorld=w; n=normalize(ori*v);")
    context = gl.create_standalone_context(require=330)
    context.simple_framebuffer((2, 2)).use()
    program = context.program(vertex_shader=source, varyings=["auditPanel", "auditWorld"])
    mesh = np.load(RIVET / "taurus/all.npz")["mesh"]
    wheel = mesh[(mesh[:, 6] > 0) & (mesh[:, 0] > 0)].astype("f4")
    x, y, z = mesh[:, :3].T
    left = mesh[
        (mesh[:, 6] < 0.1)
        & (x < -0.08)
        & (y > -2.05)
        & (y < 1.35)
        & (z > -0.55)
        & (z < 0.58)
        & np.isin(mesh[:, 8], (0, 1))
        & (mesh[:, 12:14].max(axis=1) < 0.02)
    ].astype("f4")
    vertex = context.buffer(wheel.tobytes())
    array = context.vertex_array(
        program,
        [(vertex, "3f 12x 2f 1f 3f 4f", "pos", "tex", "indexM", "pigment", "structure")],
        skip_errors=True,
    )
    output = context.buffer(reserve=len(wheel) * 24)
    left_vertex = context.buffer(left.tobytes())
    left_array = context.vertex_array(
        program,
        [(left_vertex, "3f 12x 2f 1f 3f 4f", "pos", "tex", "indexM", "pigment", "structure")],
        skip_errors=True,
    )
    left_output = context.buffer(reserve=len(left) * 24)
    cell = context.texture3d((24, 52, 18), 3, dtype="f2")
    cell.filter = (gl.LINEAR, gl.LINEAR)
    cell.use(17)
    program["cellField"] = 17
    program["deflect"] = True
    program["type"] = 2
    matrix(program, "vp", np.eye(4))
    world = np.load(RIVET / "path.npz")
    structure = np.load(RIVET / "structure.npz")["state"]
    cells = np.load(RATCHET / "lock/buckle-locked.npz")["offset"]
    correction = np.load(HERE / "correction.npz")
    records = []
    local_records = []
    left_reference = None
    frames = len(correction["time_s"])
    for frame in range(frames):
        position = world["pos"][HIT + frame]
        rotation = world["rot"][HIT + frame]
        cell.write(cells[frame].astype("f2").tobytes())
        cell.use(17)
        matrix(program, "ori", rotation[3])
        values = {
            "time": frame / 120.0,
            "structureLeft": tuple(structure[frame, 0]),
            "structureRight": tuple(structure[frame, 1]),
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
        points = np.frombuffer(output.read(), "f4").reshape(-1, 6)[:, 3:]
        maximum = 0.0
        count = 0
        for section, (lower, upper) in enumerate(SECTIONS):
            shift = correction["curb_x_m"][frame, section]
            for half_width, short, bottom, top in (
                (0.183, 0.004, 0.0, 0.28),
                (0.186, 0.0045, 0.2335, 0.2805),
            ):
                low = np.array((5.803 + shift - half_width, lower + short, bottom))
                high = np.array((5.803 + shift + half_width, upper - short, top))
                distance = np.minimum(points - low, high - points)
                depth = np.min(distance, axis=1)
                maximum = max(maximum, float(depth.max(initial=-1.0)))
                count += int(np.count_nonzero(depth > 1e-5))
        records.append((frame, max(0.0, maximum), count))
        if frame >= 81:
            left_array.transform(left_output, mode=gl.POINTS)
            panel = np.frombuffer(left_output.read(), "f4").reshape(-1, 6)[:, :3]
            if left_reference is None:
                left_reference = panel.copy()
            drift = np.linalg.norm(panel - left_reference, axis=1)
            local_records.append((frame, float(drift.max()), int(np.count_nonzero(drift > 0.001))))
    table = np.asarray(records)
    local_table = np.asarray(local_records)
    np.savetxt(
        HERE / "shader-clearance.tsv",
        table,
        delimiter="\t",
        fmt=("%d", "%.9f", "%d"),
        header="frame\tmaximum_wheel_curb_intrusion_m\tvertices_inside",
        comments="",
    )
    np.savetxt(
        HERE / "left-lock.tsv",
        local_table,
        delimiter="\t",
        fmt=("%d", "%.9f", "%d"),
        header="frame\tmaximum_left_local_drift_m\tvertices_above_1mm",
        comments="",
    )
    report = {
        "frames": frames,
        "wheel_triangle_vertices": len(wheel),
        "maximum_rendered_wheel_curb_intrusion_m": float(table[:, 1].max()),
        "maximum_rendered_vertices_inside": int(table[:, 2].max()),
        "left_lock": {
            "frames": [81, frames - 1],
            "triangle_vertices": len(left),
            "maximum_local_drift_m": float(local_table[:, 1].max()),
            "maximum_vertices_above_1mm": int(local_table[:, 2].max()),
            "status": "pass" if local_table[:, 1].max() <= 1e-6 else "fail",
        },
        "status": "pass" if table[:, 1].max() <= 1e-5 else "fail",
        "note": "Transform feedback from the final shader; checks right-wheel triangle vertices against all translated finite curb boxes.",
    }
    (HERE / "shader-clearance.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

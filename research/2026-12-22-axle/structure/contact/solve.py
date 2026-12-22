#!/usr/bin/env python3
"""Choose the least upper-body response that satisfies roof non-penetration."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import moderngl as gl
import numpy as np


scene_build = sys.modules.get("__main__")
if scene_build is None or not hasattr(scene_build, "prepare_project"):
    raise RuntimeError("run with: python ../render.py --solve-contact")

HERE = Path(__file__).resolve().parent
STRUCTURE = HERE.parent
ROOT = HERE.parents[3]
SCRATCH = ROOT / ".runtime/axle-contact"
RIVET = ROOT / ".runtime/rivet"
RATCHET = ROOT / ".runtime/ratchet"
SILVER = HERE.parents[2] / "2026-12-21-silverprint"
HIT = 6433 * 5
TARGET = .0005
START, END = 177, 260
MAX_RESPONSE = 283
GRID_Y = -2.55 + .1 * np.arange(52)
GRID_Z = -.75 + .1 * np.arange(18)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def matrix(program: gl.Program, name: str, value: np.ndarray) -> None:
    if name in program:
        program[name].write(np.ascontiguousarray(value.T, "f4").tobytes())


def parameter(program: gl.Program, name: str, value) -> None:
    if name in program:
        program[name].value = value


def main() -> None:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    scene_build.prepare_runtime()
    project = scene_build.prepare_project()
    source = (project / "stage/camera.vert").read_text()
    source = source.replace("out vec3 w,n,local,base;", "out vec3 w,n,local,base;\nout vec3 auditPanel;")
    source = source.replace(" w=ori*p+centre;", " auditPanel=p; w=ori*p+centre;")
    context = gl.create_standalone_context(require=330)
    context.simple_framebuffer((2, 2)).use()
    program = context.program(vertex_shader=source, varyings=["auditPanel"])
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
    output = context.buffer(reserve=len(vertices) * 12)
    cell = context.texture3d((24, 52, 18), 3, dtype="f2")
    cell.filter = (gl.LINEAR, gl.LINEAR)
    cell.use(17)
    program["cellField"] = 17
    program["deflect"] = True
    program["type"] = 2
    matrix(program, "vp", np.eye(4))

    world = np.load(RIVET / "path.npz", allow_pickle=False)
    dz = np.loadtxt(SILVER / "landing/dz.tsv", skiprows=1)[:, 1]
    state_pack = np.load(RIVET / "structure.npz", allow_pickle=False)
    state = np.asarray(state_pack["state"], np.float32)
    cache_path = RATCHET / "lock/buckle-locked.npz"
    cache = np.asarray(np.load(cache_path, allow_pickle=False)["offset"], np.float32)
    z, y = np.meshgrid(GRID_Z, GRID_Y, indexing="ij")
    upper_zy = (z >= .25) & (y >= -1.95) & (y <= 1.2)
    upper = np.broadcast_to(upper_zy[:, :, None], cache.shape[1:4])
    material = vertices[:, 8].astype(int)
    top_paint = np.isin(material, (0, 1, 2)) & (vertices[:, 2] > .4)

    def clearance(frame: int, response: int) -> float:
        position = world["pos"][HIT + frame].copy()
        position[3, 2] += dz[frame]
        rotation = world["rot"][HIT + frame]
        field = cache[frame].copy()
        field[upper] = cache[response, upper]
        cell.write(field.astype("f2").tobytes())
        cell.use(17)
        matrix(program, "ori", rotation[3])
        values = {
            "time": frame / 120,
            "structureLeft": tuple(state[response, 0]),
            "structureRight": tuple(state[response, 1]),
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
        panel = np.frombuffer(output.read(), "f4").reshape(-1, 3)
        pre = panel[top_paint] @ rotation[3].T + position[3]
        return float(pre[:, 2].min())

    mapping = np.arange(len(cache), dtype=np.int32)
    selected = 176
    rows = []
    for frame in range(START, END + 1):
        selected = min(selected, MAX_RESPONSE)
        value = clearance(frame, selected)
        while value < TARGET and selected < MAX_RESPONSE:
            selected += 1
            value = clearance(frame, selected)
        mapping[frame] = selected
        rows.append((frame, selected, value))
        if frame % 10 == 0:
            print("solve", frame, selected, f"{value:.6f}", flush=True)

    contact_cache = cache.copy()
    contact_state = state.copy()
    for frame in range(START, END + 1):
        contact_cache[frame, upper] = cache[mapping[frame], upper]
        contact_state[frame] = state[mapping[frame]]
    cache_out = SCRATCH / "buckle-contact-driven.npz"
    state_out = SCRATCH / "structure-contact-driven.npz"
    np.savez_compressed(cache_out, offset=contact_cache.astype(np.float16))
    np.savez_compressed(
        state_out, channels=state_pack["channels"], state=contact_state,
        model_sha256=state_pack["model_sha256"], world_sha256=state_pack["world_sha256"],
        schema=np.asarray("axle-contact-driven-v1"),
    )
    np.savetxt(
        HERE / "response-map.tsv", np.asarray(rows), delimiter="\t",
        fmt=["%d", "%d", "%.8f"], header="physics_frame\tresponse_frame\tpreclamp_top_paint_min_z_m", comments="",
    )
    report = {
        "schema": "axle-contact-driven-response-map-v1",
        "target_preclamp_clearance_m": TARGET,
        "solved_frames": [START, END],
        "first_response_frame": int(next(frame for frame in range(START, END + 1) if mapping[frame] >= 177)),
        "maximum_response_lag_frames": int(max(frame - mapping[frame] for frame in range(START, END + 1))),
        "minimum_solved_clearance_m": float(min(row[2] for row in rows)),
        "mapping_monotonic": bool(np.all(np.diff(mapping[START:END + 1]) >= 0)),
        "maximum_response_lead_frames": int(max(mapping[frame] - frame for frame in range(START, END + 1))),
        "response_lookup_note": "later samples are used only as a monotone plastic-response magnitude lookup after measured contact",
        "non_upper_lattice_bit_identical": bool(np.array_equal(contact_cache[:, ~upper], cache[:, ~upper])),
        "after_solve_window_bit_identical": bool(np.array_equal(contact_cache[END + 1:], cache[END + 1:])),
        "source_cache_sha256": sha256(cache_path),
        "output_cache_sha256": sha256(cache_out),
        "output_structure_sha256": sha256(state_out),
    }
    (HERE / "solve.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    context.release()


if __name__ == "__main__":
    main()

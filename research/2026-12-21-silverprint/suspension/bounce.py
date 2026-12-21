#!/usr/bin/env python3
"""Read final mesh height above the road during roof landing. No motion correction."""

from __future__ import annotations

import sys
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
    destination = HERE.parent/'landing' if '--landing' in sys.argv else HERE
    dz=np.loadtxt(destination/'dz.tsv',skiprows=1)[:,1] if destination!=HERE else np.zeros(480)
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
    # Normals do not affect final position. Keep all other shader inputs.
    unique=np.unique(np.ascontiguousarray(mesh[:,[0,1,2,*range(6,mesh.shape[1])]]),axis=0,return_index=True)[1]
    vertices=mesh[unique].astype('f4')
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
    world = np.load(RIVET / "path.npz")
    structure = np.load(RIVET / "structure.npz")["state"]
    cells = np.load(RATCHET / "lock/buckle-locked.npz")["offset"]
    correction = np.load(HERE / "correction.npz")
    records = []
    frames = len(correction["time_s"])
    check_markers='--markers' in sys.argv
    margins=[]
    supports=[]
    paint=np.isin(vertices[:,8],[0,1,2])&(vertices[:,2]>.4)
    for frame in range(0 if check_markers else 165,frames):
        position = world["pos"][HIT + frame].copy()
        position[3,2]+=dz[frame]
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
        if check_markers:
            margins.append((frame,12.06-.351-points[:,0].max()))
            if frame>=165:
                heights=points[:,2]
                low=int(np.argmin(heights))
                rear=heights[vertices[:,1]<-1.6]
                supports.append((frame,heights[low],vertices[low,8],*vertices[low,:3],heights[paint].min(),rear.min()))
            continue
        z=points[:,2]
        assert np.isfinite(z).all()
        records.append((frame,frame/120.,position[3,2],z.min(),np.count_nonzero(z<.015),np.count_nonzero(z<.035)))
    if check_markers:
        assert '--landing' in sys.argv
        np.savetxt(HERE.parent/'ground'/'clearance.tsv',margins,delimiter='\t',fmt=('%d','%.6f'),header='frame\tmin_clearance_to_marker_lane_m',comments='')
        np.savetxt(HERE.parent/'ground'/'support.tsv',supports,delimiter='\t',fmt=('%d','%.6f','%d',*['%.6f']*5),header='frame\tmin_z\tmaterial_id\tlocal_x\tlocal_y\tlocal_z\ttop_paint_min_z\trear_min_z',comments='')
        print('minimum lateral margin',min(x[1] for x in margins))
        context.release()
        return
    a=np.asarray(records)
    np.savetxt(destination/'height.tsv',a,fmt=('%d','%.6f','%.6f','%.6f','%d','%d'),delimiter='\t',
        header='frame\ttime_s\tcentre_z_m\tlowest_z_m\tvertices_below_15mm\tvertices_below_35mm',comments='')
    b=a[(a[:,0]>=203)&(a[:,0]<345)]
    peak=b[b[:,3].argmax()]
    print('vertices',len(vertices),'peak',peak)
    for level in (.015,.035,.05):
        above=a[(a[:,0]>=203)&(a[:,3]>level),0].astype(int)
        print('threshold',level,[(v[0],v[-1]) for v in np.split(above,np.flatnonzero(np.diff(above)>1)+1) if len(v)])
    context.release()

if __name__=='__main__':main()

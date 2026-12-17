"""Skin the expanded driver mesh onto the V16 articulated occupant track."""

from __future__ import annotations

from pathlib import Path

import numpy as np


NAMES = ("pelvis", "torso", "head", "left-arm", "right-arm")

# Integration contract for the main vertex shader.  Use mode 6 with ``model``
# and ``lastModel`` set to the current and previous vehicle-body matrices.  The
# existing steering lock runs after this blend, with its mode test changed from
# ``mode==5`` to ``mode==6``.
GLSL_DECLARATIONS = r"""
in vec4 skinA;
in float skinB;
uniform mat4 human[5],oldHuman[5];
vec3 humanPoint(vec3 q,bool oldFrame){
    vec4 w=vec4(skinA.x,skinA.y,skinA.z,skinA.w);
    vec4 h=vec4(q,1.);
    vec4 r=(oldFrame?oldHuman[0]:human[0])*h*w.x;
    r+=(oldFrame?oldHuman[1]:human[1])*h*w.y;
    r+=(oldFrame?oldHuman[2]:human[2])*h*w.z;
    r+=(oldFrame?oldHuman[3]:human[3])*h*w.w;
    r+=(oldFrame?oldHuman[4]:human[4])*h*skinB;
    return r.xyz;
}
vec3 humanNormal(vec3 q){
    vec3 r=mat3(human[0])*q*skinA.x;
    r+=mat3(human[1])*q*skinA.y;
    r+=mat3(human[2])*q*skinA.z;
    r+=mat3(human[3])*q*skinA.w;
    r+=mat3(human[4])*q*skinB;
    return normalize(r);
}
"""

GLSL_VERTEX_BRANCH = r"""
if(mode==6){
    v=humanPoint(coord,false);
    p=humanPoint(coord,true);
    n=humanNormal(normal);
}
"""


def shader_source(source: str) -> str:
    """Add weighted occupant skinning to the shared V15 vertex shader."""
    assert "in float tag;" in source and "role=int(tag+.5);" in source
    assert "if(mode==5)" in source
    source = source.replace("in float tag;", "in float tag;\n" + GLSL_DECLARATIONS, 1)
    source = source.replace(
        "role=int(tag+.5);", "role=int(tag+.5);\n    " + GLSL_VERTEX_BRANCH.strip(), 1
    )
    return source.replace("if(mode==5)", "if(mode==6)", 1)


def vertex_array(ctx, program, rows: np.ndarray, skin: np.ndarray):
    """Create the sole occupant VAO with five additional skin attributes."""
    assert rows.shape == (len(skin), 10) and skin.shape[1] == 5
    packed = np.ascontiguousarray(np.column_stack((rows, skin)), dtype=np.float32)
    buffer = ctx.buffer(packed.tobytes())
    return ctx.vertex_array(
        program,
        [(buffer, "3f 3f 3f 1f 4f 1f", "coord", "normal", "colour", "tag", "skinA", "skinB")],
    )


def matrix_bytes(matrices: np.ndarray) -> bytes:
    """Pack five NumPy column-vector matrices for an OpenGL uniform array."""
    assert matrices.shape == (5, 4, 4)
    return np.ascontiguousarray(matrices.transpose(0, 2, 1), dtype=np.float32).tobytes()


def labels(rows: np.ndarray) -> np.ndarray:
    """Assign whole expanded triangles, preserving vertex order and winding."""
    assert rows.ndim == 2 and rows.shape[1] == 10 and len(rows) % 3 == 0
    centre = rows.reshape(-1, 3, 10)[:, :, :3].mean(axis=1)
    label = np.full(len(centre), 1, dtype=np.int8)
    label[centre[:, 2] < 0.92] = 0
    label[centre[:, 2] > 1.34] = 2
    arms = (centre[:, 2] >= 0.90) & (centre[:, 2] <= 1.34) & (centre[:, 1] > -0.20)
    label[arms & (centre[:, 0] < -0.47)] = 3
    label[arms & (centre[:, 0] >= -0.47)] = 4
    return label


def smoothstep(edge0: float, edge1: float, value: np.ndarray) -> np.ndarray:
    t = np.clip((value - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def weights(rows: np.ndarray) -> np.ndarray:
    """Return seamless five-region weights for every expanded mesh vertex."""
    assert rows.ndim == 2 and rows.shape[1] == 10
    x, y, z = rows[:, :3].T
    result = np.zeros((len(rows), len(NAMES)), dtype=np.float32)

    # Pelvis and legs transition through the abdomen.  The upper body is the
    # residual field, so every point remains owned even outside authored bounds.
    pelvis = 1.0 - smoothstep(0.82, 1.02, z)
    head = smoothstep(1.25, 1.41, z) * (1.0 - 0.22 * smoothstep(0.02, 0.31, y))
    reach = smoothstep(-0.22, 0.24, y) * smoothstep(0.88, 1.04, z) * (
        1.0 - smoothstep(1.28, 1.39, z)
    )
    # Wide lateral ramps overlap the upper torso, avoiding a hard shoulder seam.
    left = reach * (1.0 - smoothstep(-0.56, -0.43, x))
    right = reach * smoothstep(-0.51, -0.38, x)
    occupied = np.clip(pelvis + head + left + right, 0.0, 0.92)
    torso = 1.0 - occupied
    result[:, 0] = pelvis
    result[:, 1] = torso
    result[:, 2] = head
    result[:, 3] = left
    result[:, 4] = right
    result /= np.maximum(result.sum(axis=1, keepdims=True), 1.0e-7)
    assert np.max(np.abs(result.sum(axis=1) - 1.0)) < 2.0e-6
    assert np.min(result) >= 0.0
    return result


def blend(
    root: Path, driver_rows: np.ndarray, accessory_rows: np.ndarray | None = None
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return one watertight mesh, five weights and five 120 Hz transforms.

    The return layout is ``rows, weights, transforms``.  ``rows`` is ``(n,10)``,
    ``weights`` is ``(n,5)`` and ``transforms`` is ``(2150,5,4,4)``.  The caller
    blends all five vehicle-local matrices on every vertex before applying the
    vehicle matrix.  ``driver_rows`` must already have hand registration applied.
    """
    root = Path(root)
    parts = [np.ascontiguousarray(driver_rows, dtype=np.float32)]
    if accessory_rows is not None and len(accessory_rows):
        parts.append(np.ascontiguousarray(accessory_rows, dtype=np.float32))
    rows = np.ascontiguousarray(np.concatenate(parts), dtype=np.float32)
    with np.load(root / "occupant" / "motion.npz", allow_pickle=False) as source:
        names = tuple(str(value) for value in source["names"])
        transforms = source["transforms"].astype(np.float32, copy=False).transpose(1, 0, 2, 3)
    assert names == NAMES and transforms.shape == (2150, 5, 4, 4)
    return rows, weights(rows), transforms


def split(
    root: Path, driver_rows: np.ndarray, accessory_rows: np.ndarray | None = None
) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """Return hard groups for diagnostics only.

    ``driver_rows`` must already have steering-wheel hand registration applied.
    The renderer must use :func:`blend`, which keeps the original mesh watertight.
    """
    root = Path(root)
    with np.load(root / "occupant" / "motion.npz", allow_pickle=False) as source:
        names = tuple(str(value) for value in source["names"])
        transforms = source["transforms"].astype(np.float32, copy=False)
    assert names == NAMES and transforms.shape == (5, 2150, 4, 4)
    sets: list[list[np.ndarray]] = [[] for _ in NAMES]
    for rows in (driver_rows, accessory_rows):
        if rows is None or len(rows) == 0:
            continue
        tri = np.ascontiguousarray(rows, dtype=np.float32).reshape(-1, 3, 10)
        group = labels(tri.reshape(-1, 10))
        for index in range(len(NAMES)):
            if np.any(group == index):
                sets[index].append(tri[group == index].reshape(-1, 10))
    result = []
    for index, name in enumerate(NAMES):
        assert sets[index], name
        rows = np.ascontiguousarray(np.concatenate(sets[index]), dtype=np.float32)
        assert len(rows) % 3 == 0 and np.all(np.isfinite(rows))
        result.append((name, rows, transforms[index]))
    return result

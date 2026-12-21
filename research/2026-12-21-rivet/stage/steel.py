#!/usr/bin/env python3
"""Procedural, deformation-aware police-car structure visible during a rollover.

The source vehicle has a detailed exterior but very little depth beneath the
floor and around broken glazing.  This module adds conservative geometry in
vehicle-local coordinates.  It never changes rigid-body poses or simulation
time.  Every triangle uses the same 16-float vertex layout as ``project.car``.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


LAYOUT = 16
GROUPS: dict[str, int] = {}


def _emit(vertices: list[list[float]], triangles: list[np.ndarray], name: str) -> None:
    block = np.asarray(vertices, np.float32).reshape(-1, LAYOUT)
    triangles.append(block)
    GROUPS[name] = GROUPS.get(name, 0) + len(block)


def _vertex(position, normal, material: int, structure=(0.0, 0.0, 0.0, 0.0)) -> list[float]:
    # pos, normal, tex, material, pigment/contact channels, structure channels
    # tex.y=-1 is reserved for these additions.  tex.x stays zero so they do
    # not enter the wheel rotation branch in camera.vert.
    return [*position, *normal, 0.0, -1.0, float(material), 0.0, 0.0, 0.0, *structure]


def box(triangles, name, centre, size, material=8, structure=(0.0, 0.0, 0.0, 0.0)):
    c = np.asarray(centre, float)
    h = np.asarray(size, float) * 0.5
    faces = (
        ((1, 0, 0), (1, 2, 6, 5)), ((-1, 0, 0), (0, 4, 7, 3)),
        ((0, 1, 0), (2, 3, 7, 6)), ((0, -1, 0), (0, 1, 5, 4)),
        ((0, 0, 1), (4, 5, 6, 7)), ((0, 0, -1), (0, 3, 2, 1)),
    )
    corners = np.asarray([[x, y, z] for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]) * h + c
    rows = []
    for normal, ids in faces:
        for a, b, d in ((ids[0], ids[1], ids[2]), (ids[0], ids[2], ids[3])):
            rows.extend((_vertex(corners[i], normal, material, structure) for i in (a, b, d)))
    _emit(rows, triangles, name)


def tube(triangles, name, start, end, radius, material=6, sides=12, structure=(0.0, 0.0, 0.0, 0.0)):
    a = np.asarray(start, float); b = np.asarray(end, float)
    axis = b - a; axis /= np.linalg.norm(axis)
    helper = np.array([0.0, 0.0, 1.0]) if abs(axis[2]) < 0.8 else np.array([1.0, 0.0, 0.0])
    u = np.cross(axis, helper); u /= np.linalg.norm(u); v = np.cross(axis, u)
    ring = [u * np.cos(t) + v * np.sin(t) for t in np.linspace(0, 2 * np.pi, sides, endpoint=False)]
    rows = []
    for i in range(sides):
        j = (i + 1) % sides
        q = [a + radius * ring[i], b + radius * ring[i], b + radius * ring[j], a + radius * ring[j]]
        for ids in ((0, 1, 2), (0, 2, 3)):
            rows.extend(_vertex(q[k], ring[i] if k < 2 else ring[j], material, structure) for k in ids)
    for point, normal, reverse in ((a, -axis, True), (b, axis, False)):
        for i in range(sides):
            j = (i + 1) % sides
            edge = [point + radius * ring[i], point + radius * ring[j]]
            pair = edge[::-1] if reverse else edge
            rows.extend((_vertex(point, normal, material, structure),
                         _vertex(pair[0], normal, material, structure),
                         _vertex(pair[1], normal, material, structure)))
    _emit(rows, triangles, name)


def coil(triangles, name, centre, height=.31, radius=.095, wire=.014, material=6):
    c = np.asarray(centre, float)
    turns = 6; samples = turns * 12 + 1
    t = np.linspace(0, turns * 2 * np.pi, samples)
    path = c + np.column_stack((radius * np.cos(t), np.zeros(samples),
                                np.linspace(-height / 2, height / 2, samples) + radius * np.sin(t)))
    for i in range(samples - 1):
        tube(triangles, name, path[i], path[i + 1], wire, material, 6)


def panel(triangles, name, points, material=7, structure=(0.0, 0.0, 0.0, 0.0)):
    """Triangulate a convex local panel as a shallow two-sided lamina."""
    q = np.asarray(points, float)
    n = np.cross(q[1] - q[0], q[2] - q[0]); n /= np.linalg.norm(n)
    rows = []
    for reverse in (False, True):
        order = list(range(len(q))) if not reverse else list(reversed(range(len(q))))
        normal = n if not reverse else -n
        for i in range(1, len(order) - 1):
            rows.extend(_vertex(q[k], normal, material, structure) for k in (order[0], order[i], order[i + 1]))
    _emit(rows, triangles, name)


def jagged_glass(triangles, side: float, y0: float, y1: float, z0: float, z1: float):
    """Add glass thickness, a torn lower edge and a few retained fragments."""
    x = side * 0.604
    lip = .018
    # Steel reveal around the opening gives the broken pane measurable depth.
    tube(triangles, "window_reveal", (x, y0, z0), (x, y1, z0), lip, 6, 6, (.28, .78, .0, .52))
    tube(triangles, "window_reveal", (x, y0, z0), (x, y0, z1), lip, 6, 6, (.38, .72, .0, .48))
    tube(triangles, "window_reveal", (x, y1, z0), (x, y1, z1), lip, 6, 6, (.38, .72, .0, .48))
    tube(triangles, "window_reveal", (x, y0, z1), (x, y1, z1), lip, 6, 6, (.58, .70, .0, .62))
    edge = np.array([z0 + .02, z0 + .15, z0 + .07, z0 + .22, z0 + .10, z0 + .18, z0 + .04])
    ys = np.linspace(y0 + .04, y1 - .04, len(edge))
    for i in range(len(edge) - 1):
        # A narrow retained strip makes the broken pane read as laminated glass.
        panel(triangles, "retained_glass",
              [(x - side * .006, ys[i], edge[i]), (x - side * .006, ys[i + 1], edge[i + 1]),
               (x - side * .006, ys[i + 1], min(z1, edge[i + 1] + .055)),
               (x - side * .006, ys[i], min(z1, edge[i] + .055))], 3,
              (.18, .58, .0, .42))


def _new_geometry() -> np.ndarray:
    global GROUPS
    GROUPS = {}
    t: list[np.ndarray] = []
    # Box-section rails, crossmembers and floor corrugations.
    for x in (-.47, .47):
        box(t, "frame_rails", (x, .05, -.625), (.105, 4.12, .105), 8)
    for y in (-1.78, -1.18, -.46, .32, 1.08, 1.76):
        box(t, "crossmembers", (0, y, -.615), (1.13, .085, .085), 8)
    for x in (-.72, -.48, -.24, 0., .24, .48, .72):
        box(t, "floor_ribs", (x, .0, -.575), (.055, 3.42, .038), 7, (0., 0., .32, .22))
    # Stamped floor sections sit behind the rails.  Small gaps around the
    # tunnel, tank and subframes keep the assembly readable without exposing
    # an empty passenger compartment.
    for x in (-.52, -.22, .22, .52):
        for y, length in ((-.96, 1.20), (.48, 1.32)):
            box(t, "stamped_floor", (x, y, -.553), (.245, length, .026), 7,
                (.0, .0, .38, .24))
    box(t, "transmission_tunnel", (0., -.12, -.574), (.20, 2.64, .078), 8,
        (.0, .0, .34, .22))
    # Front and rear cradles, their triangular control arms and suspension.
    for y in (-1.375, 1.522):
        box(t, "subframes", (0, y, -.60), (1.34, .36, .085), 8)
        for side in (-1, 1):
            hub = np.array([side * .81, y, -.31])
            panel(t, "control_arms", [(side * .18, y - .17, -.62), (side * .18, y + .17, -.62), hub], 6)
            tube(t, "dampers", hub + [0, 0, -.03], [side * .64, y, -.17], .025, 6, 10)
            coil(t, "springs", (side * .61, y, -.385), .31, .092, .013, 6)
    # Driveline, differentials, heat shields and exhaust system.
    tube(t, "driveshaft", (0, -1.36, -.655), (0, 1.38, -.655), .044, 6, 14)
    for y in (-1.40, 1.47):
        tube(t, "differentials", (-.18, y, -.61), (.18, y, -.61), .105, 8, 16)
        for side in (-1, 1):
            tube(t, "halfshafts", (side * .12, y, -.61), (side * .76, y, -.31), .025, 6, 10)
    box(t, "fuel_tank", (.42, .48, -.625), (.58, .93, .125), 7)
    box(t, "heat_shield", (-.36, -.25, -.59), (.34, 1.34, .025), 6)
    tube(t, "exhaust", (-.39, 1.80, -.675), (-.39, -.74, -.675), .026, 6, 12)
    tube(t, "exhaust", (-.39, -.74, -.675), (-.68, -1.98, -.64), .026, 6, 12)
    box(t, "muffler", (-.42, .94, -.635), (.31, .62, .105), 6)
    # Cabin reinforcements stay linked to the reduced structure solve.
    for y in (-.86, -.30, .10):
        box(t, "roof_bows", (0, y, .619), (1.30, .055, .038), 8, (.72, .68, 0., .74))
    for side in (-1, 1):
        box(t, "sill_inner", (side * .73, -.28, -.275), (.11, 2.83, .12), 8, (.0, .34, .82, .66))
        jagged_glass(t, side, -.92, .146, .28, .509)
    # Rear-floor folds remain visible when the car settles upside down.
    for y in (-1.02, -.76, -.50):
        panel(t, "crumple_folds", [(-.75, y, -.34), (.75, y, -.34),
                                    (.68, y + .08, -.29), (-.68, y + .08, -.29)], 6,
              (.0, .0, .48, .32))
    return np.vstack(t).astype(np.float32)


def augment(data: np.ndarray) -> np.ndarray:
    """Return ``data`` with underbody, safety-cell and glazing detail appended."""
    data = np.asarray(data, np.float32)
    if data.ndim != 2 or data.shape[1] != LAYOUT:
        raise ValueError(f"expected [N,{LAYOUT}] assembled police vertices, got {data.shape}")
    # The source contains a broad, nearly planar belly used for a photographic
    # projection.  Open only its central downward-facing service bay.  Rockers,
    # wheel wells, bumpers and every exterior silhouette triangle are retained.
    tri = data.reshape(-1, 3, LAYOUT)
    pos, normal, material, tex = tri[:, :, :3], tri[:, :, 3:6], tri[:, :, 8], tri[:, :, 6:8]
    service_bay = (
        np.all(tex[:, :, 0] < .1, axis=1)
        & np.all(np.isin(material.astype(np.int16), (7, 8, 14, 15)), axis=1)
        & np.all(np.abs(pos[:, :, 0]) < .75, axis=1)
        & np.all((pos[:, :, 1] > -1.90) & (pos[:, :, 1] < 1.80), axis=1)
        & np.all(pos[:, :, 2] < -.38, axis=1)
        & (normal[:, :, 2].mean(axis=1) < -.30)
    )
    data = tri[~service_bay].reshape(-1, LAYOUT)
    addition = _new_geometry()
    if not np.isfinite(addition).all():
        raise ValueError("non-finite procedural vehicle vertex")
    result = np.vstack((data, addition))
    # Keep the removal count available without changing the public interface.
    GROUPS["replaced_undertray_vertices"] = int(np.count_nonzero(service_bay) * 3)
    return result


def audit(base: np.ndarray, enhanced: np.ndarray) -> dict:
    extra = enhanced[enhanced[:, 7] < -.5]
    material, count = np.unique(extra[:, 8].astype(int), return_counts=True)
    points = extra[:, :3].reshape(-1, 3, 3)
    doubled_area = np.linalg.norm(np.cross(points[:, 1] - points[:, 0],
                                            points[:, 2] - points[:, 0]), axis=1)
    source_min, source_max = base[:, :3].min(0), base[:, :3].max(0)
    extra_min, extra_max = extra[:, :3].min(0), extra[:, :3].max(0)
    report = {
        "schema": "braid-procedural-police-structure-v1",
        "source_vertices": int(len(base)),
        "replaced_undertray_vertices": int(GROUPS.get("replaced_undertray_vertices", 0)),
        "added_vertices": int(len(extra)),
        "added_triangles": int(len(extra) // 3),
        "final_vertices": int(len(enhanced)),
        "groups": dict(sorted(GROUPS.items())),
        "materials": {str(a): int(b) for a, b in zip(material, count)},
        "bounds_min_m": extra_min.round(5).tolist(),
        "bounds_max_m": extra_max.round(5).tolist(),
        "inside_source_bounds": bool(np.all(extra_min >= source_min) and np.all(extra_max <= source_max)),
        "degenerate_triangles": int(np.count_nonzero(doubled_area < 1e-9)),
        "minimum_triangle_double_area_m2": float(doubled_area.min()),
        "minimum_normal_length": float(np.linalg.norm(extra[:, 3:6], axis=1).min()),
        "marked_vertices": int(np.count_nonzero(extra[:, 7] == -1.0)),
        "nonfinite": int(np.size(extra) - np.count_nonzero(np.isfinite(extra))),
        "rigid_pose_or_timing_changed": False,
    }
    if (report["nonfinite"] or report["degenerate_triangles"]
            or not report["inside_source_bounds"] or report["marked_vertices"] != len(extra)):
        raise ValueError(report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    model = dict(np.load(root / ".runtime/recoil/models/police.npz"))
    ty = model["wheel"].reshape(-1).astype(int)
    pigment = model["centers"][ty].copy()
    base = np.column_stack((model["vertices"], model["normals"], ty, ty,
                            model["mat"].reshape(-1), pigment,
                            np.zeros((len(ty), 4), np.float32))).astype(np.float32)
    enhanced = augment(base)
    report = audit(base, enhanced)
    if args.audit:
        args.audit.parent.mkdir(parents=True, exist_ok=True)
        args.audit.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

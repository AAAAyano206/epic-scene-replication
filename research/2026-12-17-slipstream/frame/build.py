#!/usr/bin/env python3
"""Fit the licensed SimReady body-in-white to the V14 black SUV cage.

The source is a merged binary STL in millimetres.  The output is an expanded
triangle stream in vehicle-local metres.  It deliberately stays inside the
225-node deformation lattice used by the renderer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source" / "nvidia-car-frame.stl"
OUTPUT = HERE / "frame.npz"


def read_binary_stl(path: Path) -> np.ndarray:
    raw = path.read_bytes()
    if len(raw) < 84:
        raise ValueError("short STL")
    count = struct.unpack_from("<I", raw, 80)[0]
    record = np.dtype(("V", 50))
    if len(raw) != 84 + count * record.itemsize:
        raise ValueError("not a canonical binary STL")
    rows = np.frombuffer(raw, dtype=record, offset=84, count=count)
    values = rows.view(np.dtype([("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")]))
    return np.asarray(values["vertices"], dtype=np.float64)


def fit(vertices_mm: np.ndarray) -> np.ndarray:
    """Map source width/length/height to the established SUV coordinates."""
    minimum = np.array((-1210.8224, -2652.5, 40.0))
    maximum = np.array((634.8224, 2302.9944, 1323.4602))
    unit = (vertices_mm - minimum) / (maximum - minimum)

    # Preserve the source stamped shapes while fitting the V14 wheelbase and
    # occupant cell.  The non-linear height stretch gives the donor saloon the
    # SUV's taller pillars without widening the roof into the exterior skin.
    x = -0.91 + 1.82 * unit[..., 0]
    y = -2.15 + 4.30 * unit[..., 1]
    z_unit = np.clip(unit[..., 2], 0.0, 1.0)
    z = 0.30 + 1.53 * np.power(z_unit, 0.91)

    # The source shell includes broad rear quarters.  Keep structural metal
    # behind the rendered skin and provide clearance at all four wheel wells.
    for axle in (-1.43, 1.47):
        distance = np.abs(y - axle)
        wheel = np.clip(1.0 - distance / 0.66, 0.0, 1.0)
        z += 0.038 * wheel * (1.0 - np.clip(np.abs(x) / 0.91, 0.0, 1.0))
    return np.stack((x, y, z), axis=-1)


def face_normals(triangles: np.ndarray) -> np.ndarray:
    normal = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    length = np.linalg.norm(normal, axis=1)
    valid = length > 1.0e-9
    if not np.all(valid):
        triangles = triangles[valid]
        normal = normal[valid]
        length = length[valid]
    return triangles, normal / length[:, None]


def colour(vertices: np.ndarray, normals: np.ndarray) -> np.ndarray:
    centre = vertices.mean(axis=1)
    # Zinc-coated steel varies subtly by stamping and orientation.  Darker
    # rocker/floor sections separate the load paths when the exterior opens.
    base = np.array((0.31, 0.335, 0.35))
    floor = np.clip((0.70 - centre[:, 2]) / 0.42, 0.0, 1.0)
    pillar = np.clip((np.abs(centre[:, 0]) - 0.60) / 0.25, 0.0, 1.0)
    roof = np.clip((centre[:, 2] - 1.46) / 0.28, 0.0, 1.0)
    orient = 0.035 * np.abs(normals[:, 2])
    result = base + orient[:, None]
    result -= floor[:, None] * np.array((0.105, 0.09, 0.075))
    result += (pillar * roof)[:, None] * np.array((0.065, 0.055, 0.035))
    return np.clip(result, 0.04, 0.62)


def box_beam(start: tuple[float, float, float], end: tuple[float, float, float], width: float, depth: float) -> np.ndarray:
    """Return a closed rectangular structural tube as twelve triangles."""
    a = np.asarray(start, dtype=np.float64)
    b = np.asarray(end, dtype=np.float64)
    axis = b - a
    axis /= np.linalg.norm(axis)
    reference = np.array((0.0, 0.0, 1.0))
    if abs(float(axis @ reference)) > 0.92:
        reference = np.array((0.0, 1.0, 0.0))
    side = np.cross(axis, reference)
    side /= np.linalg.norm(side)
    up = np.cross(side, axis)
    corners = np.asarray(
        [
            a - side * width / 2 - up * depth / 2,
            a + side * width / 2 - up * depth / 2,
            a + side * width / 2 + up * depth / 2,
            a - side * width / 2 + up * depth / 2,
            b - side * width / 2 - up * depth / 2,
            b + side * width / 2 - up * depth / 2,
            b + side * width / 2 + up * depth / 2,
            b - side * width / 2 + up * depth / 2,
        ]
    )
    faces = np.asarray(
        [
            (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
            (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5),
            (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7),
        ],
        dtype=np.int64,
    )
    return corners[faces]


def suv_upper_frame() -> np.ndarray:
    """SUV-specific upper load paths aligned to the established shell openings.

    The donor CAD is a saloon and its greenhouse cannot be stretched into this
    SUV without exposing rails across the glazing.  These members use the
    measured pillar stations of the V14 render mesh and stay 6--10 cm inboard
    of the exterior pillar skins.
    """
    beams: list[np.ndarray] = []
    add = lambda a, b, w, d: beams.append(box_beam(a, b, w, d))

    # Roof side rails and headers sit below the exterior roof extrusion.
    for x in (-0.83, 0.83):
        add((x, -1.94, 1.76), (x, 0.50, 1.76), 0.075, 0.070)
    for y in (-1.94, -1.19, -0.16, 0.50):
        add((-0.83, y, 1.76), (0.83, y, 1.76), 0.070, 0.060)

    # Four pillar stations match the D/C/B/A apertures in the exterior mesh.
    # Two-piece slightly kinked pillars read as stamped reinforcements rather
    # than diagonal roll-cage bars through the windows.
    for x in (-0.89, 0.89):
        sign = -1.0 if x < 0 else 1.0
        for y, lower_z in ((-1.94, 1.05), (-1.19, 1.12), (-0.16, 1.10), (0.64, 1.12)):
            lower = (sign * 0.89, y, lower_z)
            shoulder = (sign * 0.86, y, 1.46)
            top_y = min(y, 0.50)
            top = (sign * 0.83, top_y, 1.76)
            add(lower, shoulder, 0.072, 0.064)
            add(shoulder, top, 0.068, 0.060)

        # Rocker and belt reinforcements close the side load paths without
        # crossing the glass area.
        add((x, -1.96, 0.48), (x, 0.72, 0.48), 0.105, 0.090)
        add((x, -1.92, 1.08), (x, 0.62, 1.08), 0.062, 0.055)

    # Floor crossmembers and tunnel distribute the pillar loads into both
    # rockers.  These remain below the glazing and cabin eye line.
    for y in (-1.52, -0.60, 0.26, 1.20):
        add((-0.89, y, 0.43), (0.89, y, 0.43), 0.095, 0.080)
    add((0.0, -1.86, 0.42), (0.0, 1.62, 0.42), 0.115, 0.105)
    return np.concatenate(beams, axis=0)


def build(source: Path = SOURCE, output: Path = OUTPUT) -> dict[str, object]:
    donor = fit(read_binary_stl(source))
    # The donor CAD includes broad floor, parcel-shelf and bulkhead sheets.
    # Through broken glazing they read as flat black walls, and the differently
    # proportioned front apron can escape the SUV skin after roof crush.  Keep
    # the stamped rails, pillars, flanges and local reinforcements, while the
    # V15 purpose-built floor and cabin provide the large closed surfaces.
    area = np.linalg.norm(np.cross(donor[:, 1] - donor[:, 0], donor[:, 2] - donor[:, 0]), axis=1) * 0.5
    # Only the donor underbody and lower stamped reinforcements transfer
    # directly.  The saloon greenhouse is intentionally excluded: retaining it
    # was the cause of the exposed sloping panel and window-crossing members.
    donor = donor[(area < 0.040) & (donor[:, :, 2].max(axis=1) < 1.10)]
    triangles = np.concatenate((donor, suv_upper_frame()), axis=0)
    triangles, normal = face_normals(triangles)
    colors = colour(triangles, normal)
    expanded = triangles.reshape(-1, 3).astype("f4")
    expanded_normal = np.repeat(normal, 3, axis=0).astype("f4")
    expanded_color = np.repeat(colors, 3, axis=0).astype("f4")
    tag = np.full(len(expanded), 41.0, dtype="f4")
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output, position=expanded, normal=expanded_normal, color=expanded_color, tag=tag)
    with source.open("rb") as stream:
        source_sha = hashlib.file_digest(stream, "sha256").hexdigest()
    report = {
        "schema": "keel15-body-in-white-v1",
        "source": str(source.relative_to(HERE.parents[2])),
        "source_sha256": source_sha,
        "license": "CC-BY-4.0",
        "donor_triangles": int(len(donor)),
        "procedural_triangles": int(len(triangles) - len(donor)),
        "source_triangles": int(len(triangles)),
        "expanded_vertices": int(len(expanded)),
        "bounds_m": [expanded.min(axis=0).tolist(), expanded.max(axis=0).tolist()],
        "output_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
    }
    (HERE / "manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    print(json.dumps(build(arguments.source, arguments.output), ensure_ascii=False))

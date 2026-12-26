#!/usr/bin/env python3
"""Read-only 3DRealCar scan coverage audit for one car directory.

Usage: python parts.py <car_dir> <report.json>

Reads only info.json, export_refined.obj and frame_*.json.  The optional
frame_*.jpg images are counted but never opened.  No network access,
no writes beside the requested report, no source-file changes.

The coverage numbers are geometric proxies: a filled top-down vehicle
footprint extrudes vertical columns to the observed top surface, and voxels
within one cell of a rasterised triangle count as covered.  They do not
establish that semantic interior or underbody details were reconstructed;
those claims are always written as "unverified".
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from collections import deque
from pathlib import Path

import numpy as np

SCHEMA = "r43-parts/1"
GROUND_CLEARANCE_M = 0.12
FOOTPRINT_CLEARANCE_M = 0.20
FOOTPRINT_CELL_M = 0.05
VOXEL_CELL_M = 0.08
GROUND_BAND_M = 0.08
BARYCENTRIC_STEPS = 5
MIN_HOLE_VOXELS = 8


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def finite(values) -> list[float]:
    return [float(x) for x in values if np.isfinite(x)]


def pct(values, ps=(0, 5, 50, 95, 100)) -> dict:
    """Small percentile summary that is safe for an empty array."""
    a = np.asarray(values, dtype=float)
    if a.size == 0:
        return {"count": 0, "min": None, "p05": None, "p50": None,
                "p95": None, "max": None}
    out = {"count": int(a.size)}
    for p, key in zip(ps, ("min", "p05", "p50", "p95", "max")):
        out[key] = float(np.percentile(a, p))
    return out


def load_mesh(path: Path):
    """Return vertices, fan-triangulated faces, raw counts and SHA-256."""
    raw = path.read_bytes()
    vertices, faces = [], []
    face_lines = invalid_face_refs = 0
    polygon_sizes: dict[int, int] = {}
    # Sequential parsing keeps negative OBJ indices meaningful.
    for line in raw.split(b"\n"):
        if line.startswith(b"v "):
            p = line.split()
            vertices.append((float(p[1]), float(p[2]), float(p[3])))
        elif line.startswith(b"f "):
            face_lines += 1
            ids = []
            for token in line.split()[1:]:
                head = token.split(b"/", 1)[0]
                if not head:
                    continue
                i = int(head)
                ids.append(i - 1 if i > 0 else len(vertices) + i)
            polygon_sizes[len(ids)] = polygon_sizes.get(len(ids), 0) + 1
            for i in range(1, len(ids) - 1):
                faces.append((ids[0], ids[i], ids[i + 1]))
    v = np.asarray(vertices, dtype=np.float64)
    if v.ndim != 2 or v.shape[1] < 3:
        raise ValueError("OBJ has no vertex positions")
    v = v[:, :3]
    f = np.asarray(faces, dtype=np.int64)
    if f.size:
        good = ((f >= 0) & (f < len(v))).all(axis=1)
        invalid_face_refs = int((~good).sum())
        f = f[good]
    else:
        f = np.zeros((0, 3), dtype=np.int64)
    return {
        "v": v, "f": f, "face_lines": face_lines,
        "invalid_face_refs": invalid_face_refs,
        "polygon_sizes": {str(k): int(n) for k, n in sorted(polygon_sizes.items())},
        "sha256": digest(raw), "bytes": len(raw),
    }


def triangle_stats(v, f):
    if len(f) == 0:
        raise ValueError("OBJ has no usable triangles")
    tri = v[f]
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    twice_area = np.linalg.norm(cross, axis=1)
    valid = np.isfinite(twice_area) & (twice_area > 1e-12)
    tri = tri[valid]
    twice_area = twice_area[valid]
    area = 0.5 * twice_area
    normals = cross[valid] / twice_area[:, None]
    return tri, area, normals, valid


def plane_height(points, coef):
    a, b, c = coef
    return (points[:, 1] - (a * points[:, 0] + b * points[:, 2] + c)) / math.sqrt(
        1.0 + a * a + b * b)


def fit_ground_plane(v):
    """Robust-ish plane y=a*x+b*z+c: lower silhouette then 0.08 m inliers."""
    y = v[:, 1]
    low = y < np.percentile(y, 30)
    if int(low.sum()) < 3:
        raise ValueError("not enough low points to fit a ground plane")

    def fit(sel):
        design = np.column_stack((v[sel, 0], v[sel, 2], np.ones(int(sel.sum()))))
        return np.linalg.lstsq(design, y[sel], rcond=None)[0]

    coef = fit(low)
    inliers = low
    for _ in range(5):
        h = plane_height(v, coef)
        inliers = np.abs(h) <= GROUND_BAND_M
        if int(inliers.sum()) < 100:
            break
        coef = fit(inliers)
    heights = plane_height(v, coef)
    inliers = np.abs(heights) <= GROUND_BAND_M
    a, b, _ = coef
    normal = np.array([-a, 1.0, -b], dtype=np.float64)
    normal /= np.linalg.norm(normal)
    return coef, normal, heights, {
        "inlier_tolerance_m": GROUND_BAND_M,
        "inlier_vertex_count": int(inliers.sum()),
        "inlier_rmse_m": float(np.sqrt(np.mean(heights[inliers] ** 2)))
        if int(inliers.sum()) else None,
    }


def dilate2(mask, radius=1):
    out = mask.copy()
    for _ in range(radius):
        p = np.pad(out, 1, constant_values=False)
        out = np.zeros_like(out)
        for dy in range(3):
            for dx in range(3):
                out |= p[dy:dy + mask.shape[0], dx:dx + mask.shape[1]]
    return out


def erode2(mask, radius=1):
    out = mask.copy()
    for _ in range(radius):
        p = np.pad(out, 1, constant_values=True)
        out = np.ones_like(out)
        for dy in range(3):
            for dx in range(3):
                out &= p[dy:dy + mask.shape[0], dx:dx + mask.shape[1]]
    return out


def fill_holes2(mask):
    """Fill 2-D holes using a four-neighbour flood from the padded border."""
    p = np.pad(mask, 1, constant_values=False)
    seen = np.zeros_like(p)
    seen[0, 0] = True
    q = deque([(0, 0)])
    while q:
        i, j = q.popleft()
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ni, nj = i + di, j + dj
            if (0 <= ni < p.shape[0] and 0 <= nj < p.shape[1]
                    and not seen[ni, nj] and not p[ni, nj]):
                seen[ni, nj] = True
                q.append((ni, nj))
    return mask | (~p & ~seen)[1:-1, 1:-1]


def label2(mask):
    """Eight-connected component labels and sizes for a small 2-D mask."""
    label = np.zeros(mask.shape, dtype=np.int32)
    sizes = [0]
    for i, j in np.argwhere(mask):
        if label[i, j]:
            continue
        number = len(sizes)
        label[i, j] = number
        q = deque([(int(i), int(j))])
        count = 0
        while q:
            y, x = q.popleft()
            count += 1
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if not (dy or dx) or not (0 <= y + dy < mask.shape[0]
                                              and 0 <= x + dx < mask.shape[1]):
                        continue
                    yy, xx = y + dy, x + dx
                    if mask[yy, xx] and not label[yy, xx]:
                        label[yy, xx] = number
                        q.append((yy, xx))
        sizes.append(count)
    return label, sizes


def dilate3(mask, radius=1):
    out = mask.copy()
    for _ in range(radius):
        p = np.pad(out, 1, constant_values=False)
        out = np.zeros_like(out)
        for dz in range(3):
            for dy in range(3):
                for dx in range(3):
                    out |= p[dz:dz + mask.shape[0], dy:dy + mask.shape[1],
                             dx:dx + mask.shape[2]]
    return out


def hole_components(mask):
    """Six-connected component sizes of uncovered voxels."""
    seen = np.zeros(mask.shape, dtype=bool)
    sizes = []
    for seed in np.argwhere(mask):
        s = tuple(int(x) for x in seed)
        if seen[s]:
            continue
        seen[s] = True
        q = deque([s])
        n = 0
        while q:
            i, j, k = q.popleft()
            n += 1
            for di, dj, dk in ((1, 0, 0), (-1, 0, 0), (0, 1, 0),
                               (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                ni, nj, nk = i + di, j + dj, k + dk
                if (0 <= ni < mask.shape[0] and 0 <= nj < mask.shape[1]
                        and 0 <= nk < mask.shape[2] and mask[ni, nj, nk]
                        and not seen[ni, nj, nk]):
                    seen[ni, nj, nk] = True
                    q.append((ni, nj, nk))
        sizes.append(n)
    sizes.sort(reverse=True)
    return sizes


def make_vehicle_model(v, tri, area, normals, vertex_heights, normal, coef):
    """Segment above-ground connected footprint, fit yaw, return local axes."""
    # Seed the footprint above low kerb/ground bumps; the final surface mask
    # still keeps everything above GROUND_CLEARANCE_M inside this footprint.
    above = vertex_heights > FOOTPRINT_CLEARANCE_M
    if int(above.sum()) < 50:
        raise ValueError("too few vertices above the ground plane")
    cell = FOOTPRINT_CELL_M
    x0, z0 = float(v[:, 0].min() - 5 * cell), float(v[:, 2].min() - 5 * cell)
    nx = int(math.ceil((float(v[:, 0].max()) + 5 * cell - x0) / cell)) + 1
    nz = int(math.ceil((float(v[:, 2].max()) + 5 * cell - z0) / cell)) + 1
    ix = np.floor((v[:, 0] - x0) / cell).astype(np.int64)
    iz = np.floor((v[:, 2] - z0) / cell).astype(np.int64)
    occ = np.zeros((nx, nz), dtype=bool)
    occ[ix[above], iz[above]] = True
    occ = dilate2(occ, 1)
    labels, sizes = label2(occ)
    if len(sizes) <= 1:
        raise ValueError("no above-ground connected footprint")
    comp = labels == int(np.argmax(sizes[1:]) + 1)
    foot = erode2(fill_holes2(dilate2(comp, 2)), 2)
    # Triangle centroids inside the filled footprint.
    cx = tri[:, :, 0].mean(axis=1)
    cz = tri[:, :, 2].mean(axis=1)
    qx = np.floor((cx - x0) / cell).astype(np.int64)
    qz = np.floor((cz - z0) / cell).astype(np.int64)
    inside = ((qx >= 0) & (qx < nx) & (qz >= 0) & (qz < nz))
    inside[inside] = foot[qx[inside], qz[inside]]
    centroid_h = tri.mean(axis=1)
    centroid_h = plane_height(centroid_h, coef)
    veh = (centroid_h > GROUND_CLEARANCE_M) & inside
    if int(veh.sum()) < 50:
        raise ValueError("above-ground footprint contains too few triangles")
    # Area-weighted yaw PCA, then choose the horizontal axis with larger span.
    c = tri[veh].mean(axis=1)
    w = area[veh]
    centre = np.average(c[:, [0, 2]], axis=0, weights=w)
    d = c[:, [0, 2]] - centre
    cov2 = (d * w[:, None]).T @ d / w.sum()
    _, vecs = np.linalg.eigh(cov2)
    candidate_axes = [vecs[:, 0], vecs[:, 1]]
    spans = [float(np.ptp(d @ ax)) for ax in candidate_axes]
    ax = candidate_axes[int(np.argmax(spans))]
    u = np.array([ax[0], 0.0, ax[1]], dtype=float)
    u -= normal * float(u @ normal)
    u /= np.linalg.norm(u)
    v = np.cross(normal, u)
    axes = np.vstack((u, v, normal)).astype(float)
    a, b, cc = coef
    origin = np.array([centre[0], a * centre[0] + b * centre[1] + cc, centre[1]])
    return veh, axes, origin


def local_coords(points, origin, axes):
    return (points - origin) @ axes.T


def voxel_surface(tri_local, area, bounds_min, cell):
    """Rasterise triangle samples onto a local 3-D voxel grid."""
    bounds_min = np.asarray(bounds_min, dtype=float)
    nx = max(1, int(math.ceil((bounds_min[3] - bounds_min[0]) / cell)))
    ny = max(1, int(math.ceil((bounds_min[4] - bounds_min[1]) / cell)))
    nz = max(1, int(math.ceil(bounds_min[5] / cell)))
    n = BARYCENTRIC_STEPS
    bary = np.array([(i / n, j / n, (n - i - j) / n)
                     for i in range(n + 1) for j in range(n + 1 - i)])
    surface = np.zeros(nx * ny * nz, dtype=bool)
    for start in range(0, len(tri_local), 12000):
        t = tri_local[start:start + 12000]
        p = (t[:, 0, None, :] * bary[None, :, 0, None]
             + t[:, 1, None, :] * bary[None, :, 1, None]
             + t[:, 2, None, :] * bary[None, :, 2, None])
        p = p.reshape(-1, 3)
        ijk = np.floor((p - bounds_min[:3]) / cell).astype(np.int64)
        ijk[:, 0] = np.clip(ijk[:, 0], 0, nx - 1)
        ijk[:, 1] = np.clip(ijk[:, 1], 0, ny - 1)
        ijk[:, 2] = np.clip(ijk[:, 2], 0, nz - 1)
        surface[(ijk[:, 0] * ny + ijk[:, 1]) * nz + ijk[:, 2]] = True
    surface = surface.reshape(nx, ny, nz)
    return surface, (nx, ny, nz)


def zone_stats(mask, surface, near1, near2, cell):
    total = int(mask.sum())
    surf = int((mask & surface).sum())
    cov1 = int((mask & near1).sum())
    cov2 = int((mask & near2).sum())
    uncovered = mask & ~near1
    sizes = hole_components(uncovered)
    big = [n for n in sizes if n >= MIN_HOLE_VOXELS]
    voxel_volume = cell ** 3
    return {
        "envelope_voxels": total,
        "envelope_volume_m3": total * voxel_volume,
        "surface_voxels": surf,
        "surface_fraction": surf / total if total else None,
        "covered_voxels_1cell": cov1,
        "coverage_1cell": cov1 / total if total else None,
        "covered_voxels_2cells": cov2,
        "coverage_2cells": cov2 / total if total else None,
        "uncovered_voxels_1cell": int(uncovered.sum()),
        "hole_components": len(sizes),
        "hole_components_ge_min_voxels": len(big),
        "largest_hole_voxels": sizes[0] if sizes else 0,
        "largest_hole_m3": (sizes[0] * voxel_volume) if sizes else 0.0,
    }


def frame_check(pose, intr, proj):
    """Return booleans for the calibration fields actually needed."""
    pose_ok = (isinstance(pose, list) and len(pose) == 16
               and all(math.isfinite(float(x)) for x in pose)
               and max(abs(float(x) - y) for x, y in
                       zip(pose[12:16], (0, 0, 0, 1))) < 1e-3)
    intr_ok = (isinstance(intr, list) and len(intr) == 9
               and all(math.isfinite(float(x)) for x in intr)
               and float(intr[0]) > 0 and float(intr[4]) > 0)
    proj_ok = (isinstance(proj, list) and len(proj) == 16
               and all(math.isfinite(float(x)) for x in proj))
    return pose_ok, intr_ok, proj_ok


def analyze(car_dir: Path):
    car = car_dir.expanduser().resolve()
    if not car.is_dir():
        raise FileNotFoundError(str(car))
    info_path, mesh_path = car / "info.json", car / "export_refined.obj"
    info_raw = info_path.read_bytes()
    info = json.loads(info_raw)
    mesh = load_mesh(mesh_path)
    v, f = mesh["v"], mesh["f"]
    tri, area, normals, valid = triangle_stats(v, f)
    coef, normal, heights, plane_info = fit_ground_plane(v)
    veh, axes, origin = make_vehicle_model(
        v, tri, area, normals, heights, normal, coef)
    tri_veh = tri[veh]
    area_veh = area[veh]
    local = local_coords(tri_veh.reshape(-1, 3), origin, axes).reshape(-1, 3, 3)
    ve = local.reshape(-1, 3)
    xmin, ymin, zmin = ve.min(axis=0)
    xmax, ymax, zmax = ve.max(axis=0)
    # The approximate box bottom is the fitted ground, not the lowest scan
    # triangle (which is excluded at GROUND_CLEARANCE_M).
    bounds = (float(xmin), float(ymin), 0.0, float(xmax), float(ymax), float(zmax))
    surface, dims = voxel_surface(local, area_veh, bounds, VOXEL_CELL_M)
    nx, ny, nz = dims
    cell = VOXEL_CELL_M
    # Filled footprint and per-column top: gaps are closed in 2-D; missing
    # tops borrow the nearest observed height, so an open roof stays visible
    # as a hole rather than inventing a surface.
    projection = surface.any(axis=2)
    foot = fill_holes2(erode2(dilate2(projection, 1), 1))
    rev = np.argmax(surface[:, :, ::-1], axis=2)
    top = np.where(projection, nz - 1 - rev, -1).astype(np.int64)
    for _ in range(max(nx, ny)):
        missing = foot & (top < 0)
        if not missing.any():
            break
        p = np.where(foot, top, -1)
        p = np.pad(p, 1, constant_values=-1)
        neighbours = np.maximum.reduce(
            [p[dy:dy + nx, dx:dx + ny]
             for dy in range(3) for dx in range(3)])
        top[missing] = neighbours[missing]
    top[top < 0] = 0
    env = foot[:, :, None] & (np.arange(nz)[None, None, :] <= top[:, :, None])
    xcent = xmin + (np.arange(nx) + 0.5) * cell
    ycent = ymin + (np.arange(ny) + 0.5) * cell
    zcent = (np.arange(nz) + 0.5) * cell
    xx = xcent[:, None, None]
    yy = ycent[None, :, None]
    zz = zcent[None, None, :]
    length, width, height = float(xmax - xmin), float(ymax - ymin), float(zmax)
    cabin = env & (xx >= xmin + 0.20 * length) & (xx <= xmin + 0.85 * length)
    cabin &= (np.abs(yy) <= 0.35 * width) & (zz >= 0.30 * height) & (zz <= 0.95 * height)
    chassis = env & (zz <= 0.25 * height)
    chassis &= (xx >= xmin + 0.10 * length) & (xx <= xmin + 0.90 * length)
    near1 = dilate3(surface, 1)
    near2 = dilate3(near1, 1)
    zones = {
        "body": zone_stats(env, surface, near1, near2, cell),
        "cabin": zone_stats(cabin, surface, near1, near2, cell),
        "chassis": zone_stats(chassis, surface, near1, near2, cell),
    }
    ground_like = (np.abs(plane_height(tri.mean(axis=1), coef)) <= GROUND_BAND_M)
    ground_like &= normals[:, 1] > 0.7
    # --- frame JSON calibration / camera orbit -------------------------
    frame_files = sorted(car.glob("frame_*.json"))
    parsed = pose_n = intr_n = proj_n = calibrated = 0
    manifest = hashlib.sha256()
    frame_bytes = 0
    positions, indices = [], []
    missing_pose = missing_intr = missing_proj = 0
    for fp in frame_files:
        raw = fp.read_bytes()
        frame_bytes += len(raw)
        manifest.update((fp.name + ":" + digest(raw) + "\n").encode())
        try:
            data = json.loads(raw)
        except Exception:
            continue
        parsed += 1
        pose_ok, intr_ok, proj_ok = frame_check(
            data.get("cameraPoseARFrame"), data.get("intrinsics"),
            data.get("projectionMatrix"))
        pose_n += int(pose_ok)
        intr_n += int(intr_ok)
        proj_n += int(proj_ok)
        missing_pose += int(not pose_ok)
        missing_intr += int(not intr_ok)
        missing_proj += int(not proj_ok)
        calibrated += int(pose_ok and intr_ok)
        if pose_ok:
            p = data["cameraPoseARFrame"]
            positions.append((float(p[3]), float(p[7]), float(p[11])))
        if isinstance(data.get("frame_index"), (int, float)):
            indices.append(float(data["frame_index"]))
    pos = np.asarray(positions, dtype=float).reshape(-1, 3)
    th = plane_height(pos, coef) if len(pos) else np.array([])
    origin_xy = origin
    rho = np.hypot(pos[:, 0] - origin_xy[0], pos[:, 2] - origin_xy[2]) if len(pos) else np.array([])
    az = np.degrees(np.arctan2(pos[:, 2] - origin_xy[2],
                               pos[:, 0] - origin_xy[0])) % 360 if len(pos) else np.array([])
    if len(az):
        occ_bins = np.zeros(36, dtype=bool)
        occ_bins[np.floor(az / 10).astype(int) % 36] = True
        extended = np.r_[occ_bins, occ_bins]
        longest = run = 0
        for flag in extended:
            run = 0 if flag else run + 1
            longest = max(longest, run)
        longest = min(longest, 36)
        s = np.sort(az)
        circular_gap = float(np.max(np.diff(np.r_[s, s[0] + 360])))
        az_coverage = float(occ_bins.mean())
        az_bins = int(occ_bins.sum())
        az_max_gap = float(longest * 10.0)
    else:
        az_coverage = az_bins = az_max_gap = circular_gap = None
    target_h = 0.5 * height
    elev = (np.degrees(np.arctan2(th - target_h, rho))
            if len(pos) else np.array([]))
    yaw_deg = float(np.degrees(np.arctan2(axes[0, 2], axes[0, 0])) % 180)
    thumb_jpgs = sorted(car.glob("frame_*.jpg"))
    thumb_bytes = sum(p.stat().st_size for p in thumb_jpgs)
    declared_images = info.get("numImages")
    index_summary = None
    if indices:
        unique_i = np.unique(indices)
        index_summary = {
            "min": float(unique_i.min()), "max": float(unique_i.max()),
            "unique": int(unique_i.size),
            "missing_in_range": int(round(unique_i.max() - unique_i.min() + 1 - unique_i.size)),
        }
    frame_sha = manifest.hexdigest()
    report = {
        "schema": SCHEMA,
        "status": "ok",
        "car_dir_name": car.name,
        "inputs": {
            "info_json": {"path": "info.json", "bytes": len(info_raw),
                          "sha256": digest(info_raw)},
            "mesh_obj": {"path": "export_refined.obj", "bytes": mesh["bytes"],
                         "sha256": mesh["sha256"]},
            "frame_json": {
                "path_pattern": "frame_*.json", "count": len(frame_files),
                "bytes_total": frame_bytes,
                "manifest_sha256": frame_sha,
                "manifest_definition": "sha256 of sorted '<filename>:<file sha256>\\n' lines",
            },
            "frame_rgb_files": {
                "path_pattern": "frame_*.jpg", "count": len(thumb_jpgs),
                "bytes_total": thumb_bytes, "opened": False,
                "used_for_geometry": False,
            },
        },
        "info_declared": {k: info.get(k) for k in
                           ("numImages", "numFaces", "numVertices",
                            "numFaces_orig", "numVertices_orig", "appVersionString",
                            "captureMode", "captureResolution")},
        "mesh_parsed": {
            "vertex_count": int(len(v)),
            "triangle_count": int(len(tri)),
            "face_lines": mesh["face_lines"],
            "invalid_face_references": mesh["invalid_face_refs"],
            "polygon_sizes": mesh["polygon_sizes"],
            "degenerate_or_invalid_triangles": int((~valid).sum()),
            "surface_area_m2": float(area.sum()),
            "world_bounds_min": [float(x) for x in v.min(axis=0)],
            "world_bounds_max": [float(x) for x in v.max(axis=0)],
            "count_matches_info": {
                "vertices": bool(info.get("numVertices") == len(v)),
                "faces": bool(info.get("numFaces") == len(tri)),
            },
        },
        "ground_plane": {
            "fit": "y = a*x + b*z + c; lower-30% start, 5 passes of 0.08 m inliers",
            "coefficients_a_b_c": [float(x) for x in coef],
            "up_normal": [float(x) for x in normal],
            **plane_info,
            "ground_like_triangle_count": int(ground_like.sum()),
            "ground_like_area_m2": float(area[ground_like].sum()),
        },
        "vehicle": {
            "segmentation": (
                "footprint seed vertices > %.2f m above plane; largest "
                "8-connected 0.05 m top-down component, filled; triangle "
                "centroids > %.2f m inside footprint" %
                (FOOTPRINT_CLEARANCE_M, GROUND_CLEARANCE_M)),
            "selected_triangle_count": int(veh.sum()),
            "selected_area_m2": float(area_veh.sum()),
            "excluded_triangle_count": int((~veh).sum()),
            "excluded_area_m2": float(area[~veh].sum()),
            "footprint_seed_clearance_m": FOOTPRINT_CLEARANCE_M,
            "surface_clearance_m": GROUND_CLEARANCE_M,
            "axes_rows_local_x_y_z": [[float(x) for x in row] for row in axes],
            "local_yaw_deg_mod_180": yaw_deg,
            "origin_world_on_ground_plane": [float(x) for x in origin],
            "surface_bounds_local_m": {
                "x": [float(xmin), float(xmax)],
                "y": [float(ymin), float(ymax)],
                "z": [float(zmin), float(zmax)],
            },
            "approx_bbox_local_m": {
                "x": [float(xmin), float(xmax)],
                "y": [float(ymin), float(ymax)],
                "z": [0.0, float(zmax)],
            },
            "dimensions_length_width_height_m": [length, width, height],
            "note": "bounding box is above-ground scan geometry, not a metric label",
        },
        "coverage": {
            "method": (
                "vehicle silhouette extruded from ground (z=0) to per-column "
                "highest rasterised surface; top gaps borrow nearest height; "
                "covered means within one voxel (Chebyshev, 0.08 m) of a triangle sample"),
            "voxel_cell_m": cell,
            "voxel_shape": [nx, ny, nz],
            "barycentric_steps": BARYCENTRIC_STEPS,
            "surface_voxels_total": int(surface.sum()),
            "zones_local_definition": {
                "body": "whole filled above-ground vehicle envelope",
                "cabin": "length 20..85 %, |width| <= 35 % of full width, height 30..95 %",
                "chassis": "length 10..90 %, height 0..25 %",
            },
            "zones": zones,
            "hole_min_voxels": MIN_HOLE_VOXELS,
            "hole_definition": "6-connected uncovered voxel components >= hole_min_voxels",
        },
        "cameras": {
            "declared_photo_count_numImages": declared_images,
            "calibration_frame_json_count": len(frame_files),
            "frame_json_parsed": parsed,
            "pose_valid": pose_n,
            "intrinsics_valid": intr_n,
            "projection_valid": proj_n,
            "calibrated_pose_and_intrinsics": calibrated,
            "invalid_pose": missing_pose,
            "invalid_intrinsics": missing_intr,
            "invalid_projection": missing_proj,
            "calibration_fraction_of_declared_photos":
                (calibrated / declared_images) if isinstance(declared_images, (int, float))
                and declared_images else None,
            "rgb_frame_jpg_count": len(thumb_jpgs),
            "frame_index_summary": index_summary,
            "pose_convention": "ARKit 4x4 row-major; camera centre = elements 3, 7, 11",
            "camera_height_above_fitted_ground_m": pct(th),
            "camera_world_y_m": pct(pos[:, 1]) if len(pos) else pct([]),
            "camera_horizontal_radius_m": pct(rho),
            "camera_elevation_from_half_height_deg": pct(elev),
            "orbit": {
                "center_world_xz": [float(origin[0]), float(origin[2])],
                "azimuth_bin_deg": 10.0,
                "azimuth_bin_count": 36,
                "azimuth_occupied_bins": az_bins,
                "azimuth_coverage_fraction": az_coverage,
                "azimuth_coverage_deg": (az_coverage * 360.0) if az_coverage is not None else None,
                "azimuth_max_empty_bin_run_deg": az_max_gap,
                "max_gap_between_sorted_camera_azimuths_deg": circular_gap,
                "azimuth_definition": "atan2(z-center_z, x-center_x), mod 360",
            },
        },
        "verification": {
            "interior": "unverified",
            "underbody": "unverified",
            "chassis": "unverified",
            "interior_geometry_proven": False,
            "underbody_geometry_proven": False,
            "reason": (
                "voxel proximity to scan triangles is not semantic or occlusion "
                "evidence that interior/underbody parts were actually reconstructed"),
        },
        "limitations": [
            "No colour, texture, segmentation labels or outside data were used.",
            "Ground and non-vehicle geometry are removed only by the stated height/footprint rule.",
            "Coverage is a voxelisation proxy at 0.08 m and depends on cell size; it is not a metric completeness proof.",
            "Interior, cabin contents and underbody are explicitly unverified, even where proxy coverage is nonzero.",
        ],
    }
    return report


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if len(argv) != 3:
        print("usage: python parts.py <car_dir> <report.json>", file=sys.stderr)
        return 2
    car, out = Path(argv[1]), Path(argv[2])
    try:
        report = analyze(car)
        code = 0
    except Exception as exc:  # Always leave an auditable report on bad input.
        report = {"schema": SCHEMA, "status": "error",
                  "car_dir_name": car.name,
                  "error": f"{type(exc).__name__}: {exc}"}
        code = 1
    out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())

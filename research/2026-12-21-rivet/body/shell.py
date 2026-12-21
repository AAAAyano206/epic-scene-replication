#!/usr/bin/env python3
"""Import selected layers of the public NHTSA/NCAC 2001 Ford Taurus FEM.

The imported body-in-white is a structural surrogate for the project's
unbranded police sedan.  It is fitted inside the existing visible shell and
therefore does not change the vehicle silhouette, rigid-body pose, wheel
locations, contact trajectory, or the 120 Hz exposure times.

The source is an LS-DYNA keyword model in millimetres.  ``apply`` accepts the
16-float assembled vertex layout used by ``stage/project.py`` and returns the
same layout with selected roof, pillar, rocker, door-intrusion and glazing
layers appended.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

import numpy as np


LAYOUT = 16
SOURCE_SHA256 = "df116e5980b929b0e491b639020cb478d64ffd2c1f96bd7c1e3317e0fc1f3785"
SOURCE_URL = (
    "https://static.nhtsa.gov/nhtsa/downloads/NRD/Research/pre-2026/"
    "TaurusBL.tar.gz"
)


def _root() -> Path:
    return Path(__file__).resolve().parents[3]


def _default_key() -> Path:
    supplied = os.environ.get("RIVET_TAURUS_KEY")
    return Path(supplied) if supplied else _root() / ".runtime/rivet/body/TaurusBL/TaurusD_BL_V4d.key"


def _default_cache() -> Path:
    return _root() / ".runtime/rivet/body/taurus-structure.npz"


def _parts(path: Path) -> dict[int, str]:
    result: dict[int, str] = {}
    with path.open(errors="replace") as source:
        rows = iter(source)
        for line in rows:
            if line.strip().upper() != "*PART":
                continue
            values: list[str] = []
            for row in rows:
                value = row.strip()
                if not value or value.startswith("$"):
                    continue
                values.append(value)
                if len(values) == 2:
                    break
            try:
                result[int(values[1].split()[0])] = values[0]
            except (IndexError, ValueError):
                continue
    return result


def _member(title: str) -> str | None:
    """Map an NCAC part title to a deformation member and render material."""
    value = title.lower()
    if "windshield" in value:
        # One physical layer is enough for rendering.  The source has four
        # coincident layers representing laminated glass construction.
        return "glass" if "top layer" in value else None
    if "rocker panel" in value:
        return "rocker"
    if "pillar" in value:
        return "pillar"
    if "roof reinforcement" in value or "roof transverse" in value:
        return "roof"
    if any(name in value for name in ("door side impact", "door side reinforce", "door up reinforce")):
        return "door"
    return None


def _shell_elements(path: Path, selected: set[int]) -> list[tuple[int, tuple[int, ...]]]:
    result: list[tuple[int, tuple[int, ...]]] = []
    mode = ""
    with path.open(errors="replace") as source:
        for line in source:
            value = line.strip()
            if value.startswith("*"):
                mode = value.upper()
                continue
            if mode != "*ELEMENT_SHELL" or not value or value.startswith("$"):
                continue
            fields = value.split()
            try:
                part = int(fields[1])
                nodes = tuple(int(field) for field in fields[2:6] if int(field))
            except (IndexError, ValueError):
                continue
            if part in selected and len(nodes) >= 3:
                result.append((part, nodes))
    return result


def _nodes(path: Path, needed: set[int]) -> dict[int, np.ndarray]:
    result: dict[int, np.ndarray] = {}
    mode = ""
    with path.open(errors="replace") as source:
        for line in source:
            value = line.strip()
            if value.startswith("*"):
                mode = value.upper()
                continue
            if mode != "*NODE" or not value or value.startswith("$"):
                continue
            fields = value.split()
            try:
                node = int(fields[0])
                if node in needed:
                    result[node] = np.asarray(fields[1:4], np.float32)
            except (IndexError, ValueError):
                continue
    missing = needed.difference(result)
    if missing:
        raise ValueError(f"missing {len(missing)} referenced FEM nodes")
    return result


def _fit(point_mm: np.ndarray) -> np.ndarray:
    """Map Taurus X-forward, Y-left, Z-up into project X-left, Y-forward, Z-up."""
    longitudinal = (point_mm[0] + 2816.0) * 0.00121
    lateral = point_mm[1] * 0.00094
    height = point_mm[2] * 0.00100 - 0.600
    return np.asarray((lateral, longitudinal, height), np.float32)


def _channels(member: str) -> np.ndarray:
    # roof rail, pillar, sill and inner-follow channels respectively
    return {
        "roof": np.asarray((0.92, 0.28, 0.0, 0.96), np.float32),
        "pillar": np.asarray((0.22, 0.94, 0.10, 0.96), np.float32),
        "rocker": np.asarray((0.0, 0.14, 0.96, 0.92), np.float32),
        "door": np.asarray((0.0, 0.46, 0.72, 0.92), np.float32),
        "glass": np.asarray((0.54, 0.68, 0.0, 0.86), np.float32),
    }[member]


def _build(key: Path) -> tuple[np.ndarray, dict]:
    titles = _parts(key)
    groups = {part: _member(title) for part, title in titles.items()}
    groups = {part: member for part, member in groups.items() if member is not None}
    elements = _shell_elements(key, set(groups))
    needed = {node for _, nodes in elements for node in nodes}
    points = _nodes(key, needed)

    rows: list[np.ndarray] = []
    counts: Counter[str] = Counter()
    part_counts: Counter[int] = Counter()
    for part, indices in elements:
        member = groups[part]
        fitted = [_fit(points[index]) for index in indices]
        # A four-node shell is split consistently along 0-2.  Degenerate
        # third/fourth node cards remain a single triangle.
        faces = ((0, 1, 2),) if len(indices) == 3 or indices[2] == indices[3] else ((0, 1, 2), (0, 2, 3))
        for face in faces:
            triangle = np.asarray([fitted[index] for index in face])
            normal = np.cross(triangle[1] - triangle[0], triangle[2] - triangle[0])
            length = float(np.linalg.norm(normal))
            if length < 1e-10:
                continue
            normal /= length
            material = 3 if member == "glass" else (7 if member in ("roof", "pillar", "rocker") else 8)
            for point in triangle:
                row = np.zeros(LAYOUT, np.float32)
                row[:3] = point
                row[3:6] = normal
                row[6:8] = (0.0, -2.0)
                row[8] = material
                row[12:16] = _channels(member)
                rows.append(row)
            counts[member] += 1
            part_counts[part] += 1

    mesh = np.asarray(rows, np.float32)
    source_bounds = np.asarray([_fit(points[node]) for node in needed])
    report = {
        "schema": "rivet-nhtsa-taurus-structure-v1",
        "source": "NHTSA/NCAC 2001 Ford Taurus detailed finite-element model",
        "source_url": SOURCE_URL,
        "source_archive_sha256": SOURCE_SHA256,
        "selected_parts": len(groups),
        "referenced_nodes": len(needed),
        "triangles": len(mesh) // 3,
        "vertices": len(mesh),
        "groups": dict(sorted(counts.items())),
        "parts": {str(part): {"title": titles[part], "triangles": part_counts[part]} for part in sorted(part_counts)},
        "bounds_min_m": source_bounds.min(axis=0).round(5).tolist(),
        "bounds_max_m": source_bounds.max(axis=0).round(5).tolist(),
        "nonfinite": int(mesh.size - np.count_nonzero(np.isfinite(mesh))),
        "degenerate_triangles_removed": int(sum(2 if len(nodes) == 4 else 1 for _, nodes in elements) - len(mesh) // 3),
        "changes_rigid_trajectory": False,
        "changes_wheel_trajectory": False,
        "changes_exposure_times": False,
        "identity_limit": "The project police sedan is unbranded. Taurus geometry is a documented structural surrogate, not a claim of exact make/model identity.",
    }
    if not len(mesh) or report["nonfinite"]:
        raise ValueError(report)
    return mesh, report


def load_or_build(key: Path | None = None, cache: Path | None = None) -> tuple[np.ndarray, dict]:
    key = key or _default_key()
    cache = cache or _default_cache()
    if not key.is_file():
        raise FileNotFoundError(
            f"NHTSA Taurus keyword model missing: {key}. Download {SOURCE_URL} and extract TaurusD_BL_V4d.key."
        )
    keyword_sha = hashlib.sha256(key.read_bytes()).hexdigest()
    if cache.is_file():
        saved = np.load(cache, allow_pickle=False)
        if str(saved["keyword_sha256"]) == keyword_sha and str(saved["schema"]) == "rivet-nhtsa-taurus-structure-v1":
            return np.asarray(saved["mesh"], np.float32), json.loads(str(saved["report"]))
    mesh, report = _build(key)
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        cache,
        mesh=mesh,
        keyword_sha256=np.asarray(keyword_sha),
        schema=np.asarray(report["schema"]),
        report=np.asarray(json.dumps(report)),
    )
    return mesh, report


def apply(mesh: np.ndarray, world=None) -> np.ndarray:
    """Append the fitted FEM structure while preserving the existing timeline."""
    del world
    mesh = np.asarray(mesh, np.float32)
    if mesh.ndim != 2 or mesh.shape[1] != LAYOUT:
        raise ValueError(f"expected [N,{LAYOUT}] assembled vehicle mesh, got {mesh.shape}")
    addition, _ = load_or_build()
    result = np.vstack((mesh, addition))
    if not np.isfinite(result).all():
        raise ValueError("non-finite fitted body structure")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--key", type=Path, default=_default_key())
    parser.add_argument("--cache", type=Path, default=_default_cache())
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args()
    mesh, report = load_or_build(args.key, args.cache)
    report["cache_vertices"] = int(len(mesh))
    if args.audit:
        args.audit.parent.mkdir(parents=True, exist_ok=True)
        args.audit.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

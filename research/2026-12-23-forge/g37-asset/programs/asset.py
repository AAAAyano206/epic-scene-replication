"""Render NCAC-derived vehicle hardware inside the frozen Rebar F shot.

The NHTSA source keyword file remains outside the repository.  This module
extracts a documented subset at run time and combines it with G33's rear
mechanical assembly.  Every vertex therefore uses the existing 120 Hz rigid
body pose, camera, contact solution and exposure times.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess as sp
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[4]
Q = Path(__file__).resolve().parents[1]
G33 = ROOT / "research/2026-12-23-forge/g33-parent/programs/chassis.py"
SOURCE = ROOT / ".runtime/rivet/taurus/all.npz"
STRUCTURE = ROOT / "research/2026-12-21-rivet/taurus/structure.json"
SOURCE_KEY = ROOT / ".runtime/rivet/body/TaurusBL/TaurusD_BL_V4d.key"

# Exhaust, front subframe, lower control structures, transaxle pan and axle.
# Part identities and material properties come from the NCAC keyword model.
PARTS = (
    2_000_044,
    2_000_046,
    2_000_047,
    2_000_048,
    2_000_052,
    2_000_065,
    2_000_112,
    2_000_144,
    2_000_567,
    2_000_604,
    2_000_605,
    2_000_606,
    2_000_609,
    2_000_610,
    2_000_611,
    2_000_612,
    2_000_613,
    2_000_654,
    2_000_656,
    2_000_727,
)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_g33():
    spec = importlib.util.spec_from_file_location("forge_g33_chassis", G33)
    if spec is None or spec.loader is None:
        raise RuntimeError(G33)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def ncac_hardware() -> tuple[np.ndarray, np.ndarray, dict]:
    if not SOURCE.is_file() or not SOURCE_KEY.is_file():
        raise FileNotFoundError("local NHTSA/NCAC Taurus source cache is missing")
    saved = np.load(SOURCE, allow_pickle=False)
    triangles = np.asarray(saved["mesh"], np.float32).reshape(-1, 3, 16)
    part = np.asarray(saved["part"])
    selected = np.isin(part, PARTS)
    source = triangles[selected]
    selected_parts = part[selected]
    if not len(source) or set(PARTS) != set(np.unique(selected_parts)):
        raise ValueError("NCAC subset is incomplete")

    vertices = source.reshape(-1, 16)
    xyz = vertices[:, :3].copy()
    normal = vertices[:, 3:6]
    exhaust = np.isin(selected_parts, (2_000_567, 2_000_654)).repeat(3)
    axle = (selected_parts == 2_000_727).repeat(3)
    transaxle = (selected_parts == 2_000_656).repeat(3)
    color = np.tile(np.asarray((0.048, 0.050, 0.047), np.float32), (len(vertices), 1))
    color[exhaust] = (0.215, 0.176, 0.112)
    color[axle] = (0.095, 0.091, 0.078)
    color[transaxle] = (0.115, 0.118, 0.110)
    rough = np.where(exhaust, 0.49, 0.68).astype("f4")
    metallic = np.where(exhaust, 0.72, 0.58).astype("f4")
    glass = np.zeros(len(vertices), np.float32)
    marker = np.full(len(vertices), 0.177, np.float32)
    packed = np.column_stack((xyz, normal, color, rough, metallic, glass, marker)).astype("f4")
    index = np.arange(len(packed), dtype="u4")

    document = json.loads(STRUCTURE.read_text())["components"]
    details = {
        str(value): {
            "title": document[str(value)]["title"],
            "triangles": int(np.count_nonzero(selected_parts == value)),
            "thickness_mm": document[str(value)].get("thickness_mm"),
            "young_mpa": document[str(value)].get("young_mpa"),
            "yield_mpa": document[str(value)].get("yield_mpa"),
        }
        for value in PARTS
    }
    report = {
        "schema": "forge-g37-ncac-hardware-v1",
        "source": "NHTSA/NCAC 2001 Ford Taurus detailed finite-element model",
        "source_page": "https://www.nhtsa.gov/crash-simulation-vehicle-models",
        "source_download": "https://static.nhtsa.gov/nhtsa/downloads/NRD/Research/pre-2026/TaurusBL.tar.gz",
        "source_archive_sha256": "df116e5980b929b0e491b639020cb478d64ffd2c1f96bd7c1e3317e0fc1f3785",
        "source_key_sha256": sha256(SOURCE_KEY),
        "cache_sha256": sha256(SOURCE),
        "triangles": len(source),
        "vertices": len(packed),
        "bounds_m": [xyz.min(0).round(6).tolist(), xyz.max(0).round(6).tolist()],
        "parts": details,
        "fit_offset_m": [0.0, 0.0, 0.0],
        "distribution": "Only original rendered images, measurements and extraction code are published. The 101 MB source keyword file is not redistributed.",
        "identity_limit": "The NCAC Taurus is used as a structural surrogate for the unbranded police sedan, not as an exact make/model claim.",
        "changes_motion": False,
        "changes_camera": False,
        "changes_contact_solution": False,
    }
    return packed, index, report


def combined_hardware(module=None) -> tuple[np.ndarray, np.ndarray, dict]:
    """Return the visible G37 assembly and a source/selection report."""
    module = module or load_g33()
    old, _, report = ncac_hardware()
    base, _ = module.assembly()
    base_triangles = base.reshape(-1, 3, base.shape[1])
    # NCAC supplies the middle and front hardware.  Retain only the G33 rear
    # section outside that source range so the new surface is not hidden by a
    # second procedural layer.
    rear = base_triangles[base_triangles[:, :, 1].mean(1) < -1.58].reshape(-1, base.shape[1])
    value = np.vstack((rear, old)).astype("f4")
    report["g33_triangles_retained"] = len(rear) // 3
    report["g33_retention_rule"] = "triangle local-Y centroid below -1.58 m, outside the selected NCAC source range"
    report["combined_triangles"] = len(value) // 3
    return value, np.arange(len(value), dtype="u4"), report


def body_without_generic_floor(module):
    """Keep the visible shell and wheels while opening its generic floor."""
    body = module.render.body.load_body()
    triangles = body.index.reshape(-1, 3)
    remove_ids = {body.part_names.index(name) for name in ("underbody", "exhaust")}
    points = body.position[triangles]
    centroid = points.mean(1)
    normals = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-8)
    generic_plate = (
        (body.part[triangles[:, 0]] == body.part_names.index("body"))
        & (centroid[:, 2] < -0.51)
        & (np.abs(centroid[:, 0]) < 0.81)
        & (np.abs(centroid[:, 1]) < 1.93)
        & (np.abs(normals[:, 2]) > 0.5)
    )
    keep = ~np.isin(body.part[triangles[:, 0]], list(remove_ids)) & ~generic_plate
    filtered = replace(body, index=triangles[keep].reshape(-1).astype(body.index.dtype))
    return filtered, {
        "removed_parts": [body.part_names[index] for index in sorted(remove_ids)],
        "removed_triangles": int((~keep).sum()),
        "removed_body_plate_triangles": int(generic_plate.sum()),
        "retained_body_triangles": int(keep.sum()),
    }


def install(module=None):
    """Install the G37 geometry into an imported Rebar/G33 render module."""
    module = module or load_g33()
    value, index, report = combined_hardware(module)
    filtered_body, floor_report = body_without_generic_floor(module)

    def combined():
        return value, index

    module.assembly = combined
    module.props.cradle = combined
    module.render.body.load_body = lambda: filtered_body
    report["generic_floor_replacement"] = floor_report
    return module, report


def main() -> None:
    module, report = install()

    module.Q = Q
    module.O = Q / "outputs"
    module.main(True)

    evidence = Q / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    report["output_sha256"] = sha256(Q / "outputs/chassis-120.mp4")
    (evidence / "asset.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")

    outputs = Q / "outputs"
    (outputs / "chassis-120.mp4").replace(outputs / "asset-120.mp4")
    (outputs / "chassis.mp4").replace(outputs / "asset.mp4")
    (outputs / "chassis-slow.mp4").replace(outputs / "asset-slow.mp4")
    g33_outputs = ROOT / "research/2026-12-23-forge/g33-parent/outputs"
    for name, fps, inputs in (
        ("compare.mp4", 24, (g33_outputs / "chassis.mp4", outputs / "asset.mp4")),
        ("compare-slow.mp4", 30, (g33_outputs / "chassis-slow.mp4", outputs / "asset-slow.mp4")),
    ):
        command = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y"]
        for item in inputs:
            command += ["-i", str(item)]
        command += ["-filter_complex", "[0:v][1:v]hstack=inputs=2[v]", "-map", "[v]", "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-threads", "3", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(outputs / name)]
        sp.run(command, check=True)


if __name__ == "__main__":
    main()

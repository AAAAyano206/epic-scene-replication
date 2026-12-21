"""Rebuild the measured field with a narrower physical-camera exclusion tube.

Forge discarded every measured Gaussian within 5.5 m of the complete camera
route, even when that Gaussian belonged to a facade outside the carriageway.
Foundry keeps the same continuous Helsinki placement and clears the two roads,
but reduces the redundant route tube to 3.2 m.  PandaSet facades retain their
single placements.  No source is copied to fill a blind spot.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
FORGE_FILE = ROOT / "2026-12-18-forge/survey/build.py"
SPEC = importlib.util.spec_from_file_location("forge_street_build", FORGE_FILE)
if SPEC is None or SPEC.loader is None:
    raise ImportError(FORGE_FILE)
forge = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(forge)

CAMERA_CLEARANCE_M = 3.2
CARRIAGEWAY_HALF_WIDTH_M = 13.7
MAXIMUM_MEASURED_SCALE_M = 2.6


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--binary", type=Path, required=True)
    args = parser.parse_args()
    with np.load(forge.SOURCE, allow_pickle=False) as source, np.load(forge.CAMERA) as camera:
        angle = math.radians(forge.YAW_DEGREES)
        points = forge.yaw_points((source["p"] - forge.REFERENCE) * forge.SCALE, angle)
        points += forge.ANCHOR
        rotations = forge.yaw_quaternions(source["q"], angle)
        scales = source["scale"].astype(np.float32) * forge.SCALE
        opacity = source["a"].astype(np.float32)
        route_distance = forge.nearest_camera_distance_xy(
            points, camera["world"][:, :3, 3].astype(np.float32)
        )
        road = ((np.abs(points[:, 0] - 340.0) < CARRIAGEWAY_HALF_WIDTH_M)
                | (np.abs(points[:, 1] - 640.0) < CARRIAGEWAY_HALF_WIDTH_M))
        route = route_distance < CAMERA_CLEARANCE_M
        # Preserve the complete measured facade envelope up to the source's
        # actual post-transform maximum.  Forge rejected the 1.55--2.46 m
        # splats wholesale.  The grade stage can reject a projected outlier
        # using local support and colour divergence without deleting its 3D
        # observation from every other camera.
        keep = (~road & ~route & (points[:, 2] >= -1.2) & (points[:, 2] <= 95.0)
                & (np.max(scales, axis=1) <= MAXIMUM_MEASURED_SCALE_M) & (opacity >= .025)
                & np.isfinite(points).all(axis=1))
        base = {
            "p": points[keep].astype(np.float32),
            "q": rotations[keep],
            "scale": scales[keep].astype(np.float16),
            "a": source["a"][keep].astype(np.float16),
            "rgb": source["rgb"][keep].astype(np.float16),
            "source": np.zeros(int(keep.sum()), np.uint8),
        }
    parts = [base,
             forge.street_facade(
                 forge.STREET / "019.npz", (378.0, 616.0, -.4), 90.0, .78,
                 (22.43, .049, 19.0, 97.0, .65, 14.0), 1),
             forge.street_facade(
                 forge.STREET / "024.npz", (354.0, 675.0, -.2), 0.0, .82,
                 (13.09, .038, 2.0, 111.0, .75, 9.2), 2)]
    arrays = {key: np.concatenate([part[key] for part in parts]) for key in base}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.output, **arrays)
    packed = np.column_stack((arrays["p"], arrays["scale"].astype(np.float32),
                              arrays["q"].astype(np.float32), arrays["rgb"].astype(np.float32),
                              arrays["a"].astype(np.float32))).astype(np.float32)
    args.binary.parent.mkdir(parents=True, exist_ok=True)
    packed.tofile(args.binary)
    report = {
        "schema": "foundry-continuous-measured-block-v1",
        "source_sha256": sha256(forge.SOURCE),
        "gaussians": int(len(arrays["p"])),
        "by_source": {str(value): int(np.sum(arrays["source"] == value))
                      for value in np.unique(arrays["source"])},
        "removed_carriageway": int(np.sum(road)),
        "removed_camera_tube": int(np.sum(route & ~road)),
        "camera_clearance_m": CAMERA_CLEARANCE_M,
        "maximum_measured_scale_m": MAXIMUM_MEASURED_SCALE_M,
        "minimum_kept_camera_distance_m": round(float(route_distance[keep].min()), 5),
        "additional_helsinki_over_forge": int(len(base["p"]) - 879169),
        "classification": "one continuous Helsinki photogrammetry placement plus two uniquely placed measured facades",
        "limitations": [
            "Helsinki source is dominated by aerial photogrammetry.",
            "PandaSet 019 and 024 are different streets and do not complete one physical intersection.",
            "The roads and dynamic foreground remain rendered geometry by design.",
        ],
    }
    args.output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()

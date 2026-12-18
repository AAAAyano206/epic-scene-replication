"""Validate source identity, placement, route clearance and camera coverage."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from district import DEFAULT, HELSINKI, PANDASET, load_placed_numpy


EXPECTED = {
    HELSINKI: "0ff291002b062d3aaf0b6d77ded8fc62f441d9a9c149860e8159ae9b14c40016",
    PANDASET / "019.npz": "223f56b31230d4f3aaf693af10fccfb48a613b7e8da5ee8a960956a3514be44d",
    PANDASET / "024.npz": "5b321bb103792d297763862b21f19fa976aeffb11798b84d7e99067407894d19",
}


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def projected_count(points: np.ndarray, packet: np.lib.npyio.NpzFile) -> tuple[int, int]:
    camera = np.column_stack((points, np.ones(len(points), dtype=np.float32))) @ packet["view"].T
    z = camera[:, 2]
    intrinsics = packet["K"]
    safe = np.where(np.abs(z) < 1e-6, 1.0, z)
    x = camera[:, 0] * intrinsics[0, 0] / safe + intrinsics[0, 2]
    y = camera[:, 1] * intrinsics[1, 1] / safe + intrinsics[1, 2]
    visible = (
        (z > 0.25) & (z < 900.0) & (x >= 0) & (x < int(packet["width"]))
        & (y >= 0) & (y < int(packet["height"]))
    )
    return int(visible.sum()), int(np.unique(points[visible, :2].astype(np.int32), axis=0).shape[0])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cameras", type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("validation.json"))
    args = parser.parse_args()
    hashes = {str(path): digest(path) for path in EXPECTED}
    for path, expected in EXPECTED.items():
        if hashes[str(path)] != expected:
            raise AssertionError(f"source hash changed: {path}")
    arrays = load_placed_numpy()
    points = arrays["p"]
    if len(points) < 1_100_000:
        raise AssertionError(f"too few retained Gaussians: {len(points)}")
    if not all(np.isfinite(arrays[key]).all() for key in ("p", "q", "scale", "a", "rgb")):
        raise AssertionError("non-finite Gaussian attribute")
    norms = np.linalg.norm(arrays["q"].astype(np.float32), axis=1)
    if float(np.max(np.abs(norms - 1))) > 0.002:
        raise AssertionError("quaternion normalization failed")
    core = (
        (points[:, 0] >= DEFAULT.clear_x_min_m) & (points[:, 0] <= DEFAULT.clear_x_max_m)
        & (points[:, 1] >= DEFAULT.clear_y_min_m) & (points[:, 1] <= DEFAULT.clear_y_max_m)
        & (points[:, 2] <= DEFAULT.clear_height_m) & (arrays["source"] == 0)
    )
    if core.any():
        raise AssertionError(f"{int(core.sum())} Helsinki splats remain in the physics foreground")
    coverage = {}
    if args.cameras:
        for path in sorted(args.cameras.glob("*.npz")):
            with np.load(path, allow_pickle=False) as packet:
                visible, cells = projected_count(points, packet)
                coverage[path.stem] = {"gaussians_in_frustum": visible, "metre_cells": cells}
        values = np.array([item["gaussians_in_frustum"] for item in coverage.values()])
        if len(values) and (np.median(values) < 45_000 or np.count_nonzero(values >= 15_000) < max(1, int(len(values) * .8))):
            raise AssertionError(f"insufficient camera coverage: {coverage}")
    report = {
        "schema": "slipway-measured-block-validation-v1",
        "source_sha256": hashes,
        "source_gaussians": 1494489,
        "placed_gaussians": int(len(points)),
        "component_counts": {
            "helsinki_photogrammetry": int((arrays["source"] == 0).sum()),
            "pandaset_019_facade": int((arrays["source"] == 1).sum()),
            "pandaset_024_facade": int((arrays["source"] == 2).sum()),
        },
        "extent_m": {"minimum": points.min(0).round(3).tolist(), "maximum": points.max(0).round(3).tolist()},
        "maximum_axis_m": round(float(arrays["scale"].astype(np.float32).max()), 4),
        "maximum_quaternion_norm_error": round(float(np.max(np.abs(norms - 1))), 7),
        "cleared_dynamic_rectangle_m": {
            "x": [DEFAULT.clear_x_min_m, DEFAULT.clear_x_max_m],
            "y": [DEFAULT.clear_y_min_m, DEFAULT.clear_y_max_m],
            "height": DEFAULT.clear_height_m,
        },
        "camera_coverage": coverage,
        "scope": "Measured static buildings and facades. Blender supplies the live road, vehicles, debris and contact shadows.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

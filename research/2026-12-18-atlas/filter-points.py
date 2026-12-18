"""Ablation only. Cull points in known free space in two or more of the 24 source views."""

import json
from pathlib import Path

import cv2
import numpy as np

root = Path(".runtime/atlas-splat")
geom = Path(".runtime/atlas-depth")
p = np.memmap(root / "points.bin", "f", mode="r").reshape(-1, 14)
cams = json.loads((geom / "cameras.json").read_text())["frames"]
counts = np.zeros(len(p), dtype=np.uint8)
positions = np.ascontiguousarray(p[:, :3])
n = 0
for row in json.loads((geom / "depth-manifest.json").read_text())["items"]:
    if "depth" not in row:
        continue
    n += 1
    cam = cams[row["cameraIndex"]]
    mat = (
        np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
        @ np.array(cam["cameraToWorld"])[:3]
        @ np.diag([1, -1, -1, 1])
    )
    mat = mat.astype("f")
    x, y, z = ((positions - mat[:, 3]) @ mat[:, :3]).T
    u = 640 * x / np.maximum(z, 0.1) + 640
    v = 640 * y / np.maximum(z, 0.1) + 360
    ids = np.flatnonzero((z > 0.2) & (u > 3) & (v > 3) & (u < 1277) & (v < 717))
    im = cv2.imread(str(geom / row["depth"]), -1)
    code = cv2.dilate(im, np.ones((7, 7), np.uint8))[
        v[ids].astype(int), u[ids].astype(int)
    ]
    depth = row["zMin"] * (row["zMax"] / row["zMin"]) ** (1 - code / 65535.0)
    counts[ids] += (code > 0) & (z[ids] < depth - np.maximum(1.5, depth * 0.08))
assert n == 24
keep = counts < 2
p[keep].tofile(root / "culled.bin")
report = {
    "total": len(p),
    "kept": int(keep.sum()),
    "removed": int((~keep).sum()),
    "source_views": n,
    "min_conflicts": 2,
    "histogram": np.bincount(counts).tolist(),
}
print(report)
(Path(__file__).parent / "culling.json").write_text(json.dumps(report, indent=2) + "\n")

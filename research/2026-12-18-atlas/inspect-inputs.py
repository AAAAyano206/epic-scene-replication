"""Audit optical depth against road Z=0 and preview the static building matte."""

import hashlib
import json
import subprocess

import cv2
import numpy as np

from compare import DIR, reel

ROOT = DIR.parent
DATA = ROOT.parents[1] / ".runtime/atlas-depth"
rows = json.loads((DATA / "depth-manifest.json").read_text())["items"]
poses = json.loads((DATA / "cameras.json").read_text())["frames"]
cam = [item["camera"] for item in poses]
assert len(rows) == len(cam) == 96
xyz = np.array([p["extrinsics"]["position"] for p in cam])
assert np.allclose(xyz[:, 1], 7.2, atol=0.5)
stats = {
    "travel_m": float(np.linalg.norm(np.diff(xyz, axis=0), axis=1).sum()),
    "depth_checks": [],
}


def road_test(row, c):
    path = DATA / row["depth"]
    pix = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    z0, z1 = row["zMin"], row["zMax"]
    # Compute the world-space height for a broad patch of road below the lens.
    u, v = np.meshgrid(np.arange(420, 862, 4), np.arange(478, 628, 3))
    code = pix[v, u]
    z = z0 * (z1 / z0) ** (1 - code / 65535.0)
    k = c["intrinsics"]
    x, y, q, w = c["extrinsics"]["quaternion"]
    up = np.array([2 * (x * y + q * w), 1 - 2 * (x * x + q * q), 2 * (y * q - x * w)])
    ray = np.stack(
        (
            (u + 0.5 - k["cx"]) / k["fx"],
            (k["cy"] - v - 0.5) / k["fy"],
            -np.ones_like(v),
        ),
        axis=2,
    )
    h = c["extrinsics"]["position"][1] + z * (ray @ up)
    err = np.abs(h[code > 0])
    assert len(err) > 1000
    return {
        "frame": row["sourceFrame"],
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "median_abs_height_m": round(float(np.median(err)), 4),
        "within_10cm": round(float(np.mean(err < 0.10)), 4),
    }


for row, c in zip(rows, cam):
    if row.get("depth"):
        stats["depth_checks"].append(road_test(row, c))
assert len(stats["depth_checks"]) == 24
print(
    "Median road errors (m)", [x["median_abs_height_m"] for x in stats["depth_checks"]]
)
print("Measured camera travel", stats["travel_m"])
video = cv2.VideoCapture(str(DIR / "base.mp4"))
path = DATA / "matte-check.mp4"
ratios = []
cmd = [
    "ffmpeg",
    "-nostdin",
    "-y",
    "-loglevel",
    "error",
    "-f",
    "rawvideo",
    "-pix_fmt",
    "bgr24",
    "-s",
    "1344x588",
    "-r",
    "24",
    "-i",
    "-",
    "-c:v",
    "libx264",
    "-threads",
    "3",
    "-pix_fmt",
    "yuv420p",
    "-crf",
    "13",
    str(path),
]
with subprocess.Popen(cmd, stdin=subprocess.PIPE) as ff:
    for i, row in enumerate(rows):
        ok, img = video.read()
        assert ok
        mask = cv2.imread(str(DATA / row["buildingMask"]), cv2.IMREAD_GRAYSCALE)
        assert mask.shape == (720, 1280)
        mask = (
            cv2.resize(mask[80:640], (1344, 588), interpolation=cv2.INTER_NEAREST) > 127
        )
        ratios.append(float(np.mean(mask)))
        check = img.copy()
        check[mask] = np.clip(
            img[mask] * 0.42 + np.array([115, 118, 18]), 0, 255
        ).astype(np.uint8)
        ff.stdin.write(check.tobytes())
    ff.stdin.close()
    assert ff.wait() == 0
stats["mask_area_fraction"] = {
    "min": min(ratios),
    "max": max(ratios),
    "mean": float(np.mean(ratios)),
}
print(stats["mask_area_fraction"])
(ROOT / "input-audit.json").write_text(json.dumps(stats, indent=2) + "\n")
reel(
    path, "青色为建筑候选区     /     本地几何检查，未使用 Atlas", DIR / "coverage.mp4"
)

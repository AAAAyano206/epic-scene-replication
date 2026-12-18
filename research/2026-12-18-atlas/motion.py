"""Compare registered brightness changes on the same façade samples across 95 transitions."""

import argparse
import json

import cv2
import numpy as np

from plates import DIR, RUNTIME

cv2.setNumThreads(3)
DATA = RUNTIME / "atlas-audit"
POSES = json.loads((DATA / "cameras.json").read_text())["frames"]
ITEMS = json.loads((DATA / "depth-manifest.json").read_text())["items"]


def load(i):
    row = ITEMS[i]
    codes = cv2.imread(str(DATA / row["depth"]), -1)
    z = row["zMin"] * (row["zMax"] / row["zMin"]) ** (1 - codes / 65535.0)
    mask = cv2.imread(str(DATA / row["buildingMask"]), 0)
    mask = cv2.erode(mask, np.ones((13, 13), np.uint8))
    mask[:88] = 0
    mask[632:] = 0
    return np.array(POSES[i]["cameraToWorld"]), z, mask > 127


def correspondences(a, b):
    m, z, mask = a
    n, z2, mask2 = b
    v, u = np.where(mask[::3, ::3])
    v, u = v * 3, u * 3
    rays = np.stack(
        ((u + 0.5 - 640) / 640, (360 - v - 0.5) / 640, -np.ones_like(v)), axis=1
    )
    other = ((rays * z[v, u, None]) @ m[:3, :3].T + m[:3, 3] - n[:3, 3]) @ n[:3, :3]
    depth = -other[:, 2]
    x = other[:, 0] * 640 / depth + 639.5
    y = 359.5 - other[:, 1] * 640 / depth
    ix = np.clip(np.rint(x).astype(int), 0, 1279)
    iy = np.clip(np.rint(y).astype(int), 0, 719)
    keep = (x >= 6) & (x < 1273) & mask2[iy, ix] & (abs(z2[iy, ix] - depth) < 0.25)
    return tuple(t[keep].astype("f") for t in (u, v, x, y))


def gray(frame):
    # All samples are evaluated on the unscaled camera grid, in the delivered 560-row gate.
    return cv2.cvtColor(
        cv2.resize(frame, (1280, 560), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY
    )


def sample(img, x, y):
    return (
        cv2.remap(img, x.reshape(-1, 1), (y - 80).reshape(-1, 1), cv2.INTER_LINEAR)
        .ravel()
        .astype("f")
    )


def evaluate(kinds):
    caps = [cv2.VideoCapture(str(DIR / (k + ".mp4"))) for k in kinds]
    prev = [gray(c.read()[1]) for c in caps]
    results = []
    a = load(0)
    for i in range(1, 96):
        b = load(i)
        u, v, x, y = correspondences(a, b)
        assert len(u) > 1000
        curr = [gray(c.read()[1]) for c in caps]
        row = {"frame": i + 1224, "samples": len(u)}
        for name, old, new in zip(kinds, prev, curr, strict=True):
            diff = np.abs(sample(old, u, v) - sample(new, x, y))
            row[name] = [round(float(np.mean(diff)), 3), int(np.percentile(diff, 95))]
        results.append(row)
        prev, a = curr, b
    for c in caps:
        c.release()
    mean = {
        name: round(float(np.mean([r[name][0] for r in results])), 3) for name in kinds
    }
    print(mean)
    report = {
        "method": "Mean absolute change in 8-bit gray at reprojected interior building pixels. Per-pair [mean,p95]. Includes reflection, blur, coding, depth errors and lighting. Not a perceptual quality score.",
        "mean_of_pair_means": mean,
        "pairs": results,
    }
    (DIR.parent / "motion.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kinds", nargs="+")
    evaluate(parser.parse_args().kinds)

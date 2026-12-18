"""Match the original 180-degree shutter on the static façades only.

Integrate a local screen-space velocity from the exact camera motion and
per-pixel metric geometry. This does not create or interpolate film frames.
"""

import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2] / ".runtime"
AUDIT = ROOT / "atlas-audit"
records = json.loads((AUDIT / "cameras.json").read_text())["frames"]
matrices = np.asarray([p["cameraToWorld"] for p in records])
items = json.loads((AUDIT / "depth-manifest.json").read_text())["items"]
cv2.setNumThreads(3)


def velocity(i, mask):
    row = items[i]
    source = cv2.imread(str(AUDIT / row["depth"]), -1)
    y, x = np.where(mask)
    z = row["zMin"] * (row["zMax"] / row["zMin"]) ** (1 - source[y, x] / 65535.0)
    rays = np.stack(
        ((x + 0.5 - 640) / 640, (360 - y - 0.5) / 640, -np.ones_like(x)), axis=1
    )
    m = matrices[i]
    world = (rays * z[:, None]) @ m[:3, :3].T + m[:3, 3]
    prev = max(0, i - 1)
    nxt = min(95, i + 1)

    def project(j):
        n = matrices[j]
        u, v, back = ((world - n[:3, 3]) @ n[:3, :3]).T
        return np.stack((-640 * u / back, 640 * v / back), axis=1)

    speed = (project(nxt) - project(prev)) / (nxt - prev)
    return y, x, np.clip(speed, -110, 110).astype(np.float32)


def expose(i, frame):
    mask = cv2.imread(str(AUDIT / items[i]["buildingMask"]), 0)
    mask[:80] = mask[640:] = 0
    y, x, v = velocity(i, mask > 127)
    count = len(x)
    nx = (count + 511) // 512
    grid = np.zeros((nx * 512, 2), np.float32)
    grid[:count, 0] = x
    grid[:count, 1] = y
    vec = np.zeros_like(grid)
    vec[:count] = v
    # sRGB transfer to weight moving specular highlights in linear light.
    lut = np.arange(256, dtype=np.float32) / 255
    lut = np.where(lut < 0.04045, lut / 12.92, ((lut + 0.055) / 1.055) ** 2.4)
    rgb = lut[frame]
    acc = np.zeros((nx, 512, 3), np.float32)
    weight = np.zeros((nx, 512), np.float32)
    for t in np.linspace(-0.24, 0.24, 17):
        pos = (grid + vec * float(t)).reshape(nx, 512, 2)
        ok = cv2.remap(mask, pos, None, cv2.INTER_NEAREST) > 127
        acc += cv2.remap(rgb, pos, None, cv2.INTER_LINEAR) * ok[:, :, None]
        weight += ok
    out = acc.reshape(-1, 3)[:count] / weight.ravel()[:count, None]
    out = np.where(out < 0.0031308, 12.92 * out, 1.055 * out ** (1 / 2.4) - 0.055)
    frame[y, x] = np.clip(np.rint(out * 255), 0, 255).astype("uint8")
    return frame


if __name__ == "__main__":
    src = ROOT / "atlas-jobs" / "windows-path-rgb"
    dst = ROOT / "atlas-shutter"
    dst.mkdir(exist_ok=True)
    for i in range(96):
        im = cv2.imread(str(src / f"frames_{i:02d}_image.jpg"))
        assert cv2.imwrite(str(dst / f"{i:04d}.png"), expose(i, im))

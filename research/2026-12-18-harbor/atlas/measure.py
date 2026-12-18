"""Make reproducible street-only comparison plates. The model outputs stay local."""

import ctypes as C
import json
import os
import time
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(2)
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
W = REPO / ".runtime/harbor/atlas"
AUDIT = REPO / ".runtime/atlas-audit"
JOBS = REPO / ".runtime/atlas-jobs"
ATLAS = REPO / "research/2026-12-18-atlas"
fwd = np.array([1, -1, -1], dtype="f")
cam = {x: json.loads((W / x / "poses.json").read_text()) for x in ["dolly", "low"]}
cam["hero"] = json.loads((AUDIT / "cameras.json").read_text())["frames"]
data = json.loads((AUDIT / "depth-manifest.json").read_text())["items"]
c_ids = np.round(np.linspace(0, 95, 24)).astype(int)
w_ids = [0, 14, 28, 49, 72, 95]
m_ids = [1, 12, 23, 28, 32, 38, 44, 49, 51, 60, 70, 80, 85, 91]
sets = (
    [("hero", i, "windows-chisel", j) for j, i in enumerate(c_ids)]
    + [("hero", i, "windows-path", i) for i in m_ids]
    + [("low", i, "witness-path", j) for j, i in enumerate(w_ids)]
)
shape = (len(sets), 720, 1280)


def get(name, i):
    if name == "hero":
        m = AUDIT / data[i]["buildingMask"]
        z = AUDIT / data[i]["depth"]
    else:
        m = W / name / f"m{i:02}.png"
        z = W / name / f"z{i:02}.png"
    dm = cv.imread(str(z), -1)
    h = 0.25 * 4800.0 ** (1.0 - dm.astype("f") / 65535.0)
    h[dm == 0] = 0.0
    return cv.imread(str(m), 0), h


def pose(name, i):
    c = cam[name][i]
    a = np.array(c["cameraToWorld"], dtype="d")
    fx = c["camera"]["intrinsics"]["fx"]
    return a, fx


def init():
    rig = np.zeros((len(sets), 13), "f")
    images = np.empty(shape + (3,), "uint8")
    depth = np.empty(shape, "f")
    masks = np.empty(shape, "uint8")
    for row, (name, i, typep, j) in enumerate(sets):
        a, fx = pose(name, i)
        A = np.linalg.inv(a)
        rig[row, :12] = (A[:3] * fwd[:, None]).flatten()
        rig[row, 12] = fx
        p = JOBS / (typep + "-rgb") / f"frames_{j:02}_image.jpg"
        images[row] = cv.imread(str(p))
        masks[row], depth[row] = get(name, i)
    return rig, images, depth, masks


lib = C.CDLL(str(W / "cover.dylib"))
lib.render.argtypes = [C.c_void_p] * 8 + [C.c_int] * 5
lib.render.restype = None


def run(params, name, i, stride=1, only_building=False):
    m, z = get(name, i)
    a, fx = pose(name, i)
    yy, xx = np.mgrid[80:640:stride, 0:1280:stride]
    r = z[yy, xx]
    b = m[yy, xx] > 127
    active = (r > 0) & (b if only_building else True)
    y = yy[active]
    x = xx[active]
    coords = np.stack(((x - 639.5) / fx, (359.5 - y) / fx, -np.ones(len(y))), axis=1)
    points = np.ascontiguousarray(
        (coords * z[y, x, None]) @ a[:3, :3].T + a[:3, 3], dtype="f"
    )
    labels = np.ascontiguousarray(m[y, x])
    colors = np.zeros((len(y), 6), "uint8")
    scores = np.zeros((len(y), 4), "uint8")
    lib.render(
        *[a.ctypes.data for a in (points, *params, labels, colors, scores)],
        len(y),
        len(sets),
        24,
        len(sets) - 6,
        int(os.environ.get("VARIANT", "0")),
    )
    out = np.zeros((*r.shape, 6), "uint8")
    out[active] = colors
    bits = np.zeros((*r.shape, 4), "uint8")
    bits[active] = scores
    prior = bits[:, :, 0] > 0
    mid = prior | (bits[:, :, 1] > 0)
    final = mid | (bits[:, :, 2] > 0)

    def ratio(mask, area):
        return round(float(np.sum(mask & area) / max(np.sum(area), 1)), 6)

    metrics = {
        "frame": 1224 + i,
        "camera": name,
        "building_px": int(b.sum()),
        "building_24": ratio(prior, b),
        "building_38": ratio(mid, b),
        "building_44": ratio(final, b),
        "overlap_3": ratio(bits[:, :, :3].sum(axis=2) >= 3, b),
        "surface_44": ratio(final, active),
        "surface_24": ratio(prior, active),
        "nonbuilding_44": ratio(final, active & ~b),
    }
    return out, active, b, prior, final, metrics


def display(out, active, b, prior, final):
    left = out[:, :, :3].copy()
    right = out[:, :, 3:].copy()
    for shot, valid in [(left, prior), (right, final)]:
        shot[~active] = [245, 240, 233]
        shot[active & ~valid & b] = [48, 85, 218]
        shot[active & ~valid & ~b] = [54, 48, 35]
    return left, right


def main():
    start = time.monotonic()
    params = init()
    for i in (0, 14, 28, 49, 72, 95):
        a = run(params, "dolly", i)
        L, R = display(*a[:-1])
        print("dolly", i, a[-1], flush=True)
        cv.imwrite(
            str(W / f"dolly-{i}.jpg"),
            np.hstack([cv.resize(v, (680, 298)) for v in (L, R)]),
        )
    print("sampled", round(time.monotonic() - start, 2), flush=True)


if __name__ == "__main__":
    main()

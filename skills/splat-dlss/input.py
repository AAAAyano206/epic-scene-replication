"""Rasterize the previous 3DGS shots again, with motion and depth before grading."""

import argparse
import os
import ctypes as ct
import json
from pathlib import Path
from time import monotonic
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np
import geometry
from field import D, draw, color

cv2.setNumThreads(1)
CUTS = sorted(
    [*geometry.BREAKWATER_CUTS, *(168 + x for x in geometry.ARCADE_CUTS), 360]
)
PICKS = [
    0,
    16,
    35,
    47,
    55,
    67,
    71,
    72,
    84,
    96,
    116,
    132,
    150,
    163,
    168,
    180,
    190,
    201,
    225,
    230,
    240,
    258,
    270,
    282,
    296,
    310,
    328,
    346,
    354,
]
HIRES = [35, 67, 84, 116, 190, 230, 282, 346]


def halton(n, base):
    f, x = 1.0, 0.0
    while n:
        f /= base
        x += f * (n % base)
        n //= base
    return x - 0.5


def jitter(i):
    start = max(c for c in CUTS if c <= i)
    k = 1 + (i - start) % 32
    return halton(k, 2), halton(k, 3)


def scale(cam, ratio):
    a = cam.copy()
    a[12:16] *= ratio
    return a


def temporal(v, old, camera, prior, w, h, offset, reset):
    fp = np.ctypeslib.ndpointer(dtype="f", flags="C_CONTIGUOUS")
    fn = ct.CDLL(str(D / os.getenv("SPLAT_LIB", "render.dylib"))).draw_temporal
    fn.argtypes = [
        ct.c_int,
        ct.c_int,
        fp,
        ct.c_int,
        ct.c_int,
        fp,
        fp,
        fp,
        fp,
        ct.c_float,
        ct.c_float,
        fp,
    ]
    fn.restype = ct.c_int
    assert old.shape == (len(v), 3) and camera.shape == prior.shape == (18,)
    cam = camera.copy()
    cam[14:16] -= offset
    image = np.empty((h, w, 5), "f")
    flow = np.empty((h, w, 3), "f")
    ret = fn(len(v), v.shape[1], v, w, h, cam, image, old, prior, *offset, flow)
    if ret:
        raise RuntimeError(ret)
    if reset:
        flow[:, :, :2] = 0.0
    near, far = camera[16:]
    z = flow[:, :, 2].clip(near, far)
    depth = np.clip(far / (far - near) * (1.0 - near / z), 0.0, 1.0)
    assert np.isfinite(flow).all() and np.isfinite(image).all()
    return color(image), depth, flow[:, :, :2], int((image[:, :, 3] < 0.01).sum())


def to_png(path, rgb):
    assert cv2.imwrite(
        str(path),
        np.uint8(np.clip(rgb[:, :, ::-1] * 255 + 0.5, 0, 255)),
        [cv2.IMWRITE_PNG_COMPRESSION, 1],
    )


def save_inputs(root, i, w=1280, h=640, benchmark=True):
    t = monotonic()
    label, cam, ww, hh, v, old, prev, cut = geometry.scene(i)
    prep = monotonic() - t
    assert w * hh == ww * h
    j = jitter(i)
    c = scale(cam, w / ww)
    pc = scale(prev, w / ww)
    t = monotonic()
    rgb, depth, motion, missing = temporal(v, old, c, pc, w, h, j, cut)
    low = monotonic() - t
    name = f"{i:03d}"
    rgba = np.ones((h, w, 4), "<f2")
    rgba[:, :, :3] = rgb
    rgba.tofile(root / (name + ".rgba"))
    depth.astype("<f4").tofile(root / (name + ".depth"))
    motion.astype("<f2").tofile(root / (name + ".mv"))
    stat = dict(
        i=i,
        label=label,
        cut=cut,
        sample_offset=j,
        ngx_jitter=[-j[0], -j[1]],
        prep=prep,
        input=low,
        groups=len(v),
        missing=missing,
        maximum=float(np.abs(motion).max()),
        p95=float(np.percentile(np.abs(motion), 95)),
        depth_min=float(depth.min()),
        depth_max=float(depth.max()),
    )
    if os.getenv("PAIRED_LANCZOS") == "1":
        # Matched spatial control: same covariance filter, no jitter, no history.
        t = monotonic()
        plain, _, _, plain_missing = temporal(v, old, c, pc, w, h, (0.0, 0.0), cut)
        stat["plain_matched"] = monotonic() - t
        stat["plain_missing"] = plain_missing
        to_png(root / (name + ".plain.png"), plain)
    if benchmark:
        t = monotonic()
        ref = draw(v, 1920, 960, scale(cam, 1920 / ww))
        native = color(ref)
        stat["native"] = monotonic() - t
        stat["ref_missing"] = int((ref[:, :, 3] < 0.01).sum())
        to_png(root / (name + ".native.png"), native)
        t = monotonic()
        static = color(draw(v, 1280, 640, scale(cam, 1280 / ww)))
        stat["low_plain"] = monotonic() - t
        to_png(root / (name + ".plain.png"), static)
        if i in HIRES:
            t = monotonic()
            ss = color(draw(v, 3840, 1920, scale(cam, 3840 / ww)))
            to_png(
                root / (name + ".ssaa.png"),
                cv2.resize(ss, (1920, 960), interpolation=cv2.INTER_AREA),
            )
            stat["ssaa"] = monotonic() - t
    if i in PICKS:
        to_png(root / (name + ".jitter.png"), rgb)
        norm = cv2.normalize(depth, None, 0, 255, cv2.NORM_MINMAX).astype("uint8")
        cv2.imwrite(
            str(root / (name + ".z.png")), cv2.applyColorMap(norm, cv2.COLORMAP_TURBO)
        )
        mag, angle = cv2.cartToPolar(
            motion[:, :, 0], motion[:, :, 1], angleInDegrees=True
        )
        hsv = np.dstack(
            [angle * 0.5, np.full_like(angle, 211), np.minimum(255, np.sqrt(mag) * 50)]
        ).astype("uint8")
        cv2.imwrite(
            str(root / (name + ".velocity.png")), cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
        )
    (root / (name + ".json")).write_text(json.dumps(stat) + "\n")
    return stat


def write_manifest(root, ids):
    lines = []
    for i in ids:
        x, y = jitter(i)
        # NGX receives the actual projection shift, opposite the subpixel sample.
        lines.append(f"{i:03d} {-x:.9f} {-y:.9f} {int(i in CUTS or i == ids[0])}\n")
    (root / "frames.txt").write_text("".join(lines))


def batch(args):
    root, ids, w, h, bench = args
    stats = []
    for i in ids:
        s = save_inputs(root, i, w, h, bench)
        stats.append(s)
        if i % 8 == 0 or i in CUTS:
            print(i, s["label"], round(s["input"], 3), s["missing"], flush=True)
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dest", type=Path)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--end", type=int, default=360)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--no-bench", action="store_true")
    args = p.parse_args()
    args.dest.mkdir(parents=True, exist_ok=True)
    ids = list(range(args.start, args.end))
    write_manifest(args.dest, ids)
    blocks = [ids[i : i + 12] for i in range(0, len(ids), 12)]
    tic = monotonic()
    with ProcessPoolExecutor(max_workers=min(len(blocks), args.workers)) as pool:
        rows = [
            row
            for block in pool.map(
                batch,
                [
                    (args.dest, block, args.width, args.width // 2, not args.no_bench)
                    for block in blocks
                ],
            )
            for row in block
        ]
    assert [r["i"] for r in rows] == ids
    results = dict(
        seconds=monotonic() - tic, workers=args.workers, width=args.width, frames=rows
    )
    (args.dest / "input.json").write_text(json.dumps(results, indent=2) + "\n")
    print("finished", len(rows), results["seconds"], flush=True)

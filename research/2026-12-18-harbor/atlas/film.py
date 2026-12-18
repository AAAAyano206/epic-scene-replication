"""4-second side-by-side novel camera and independently check every sample."""

import hashlib
import json
import os
import subprocess
import sys
import time

import cv2 as cv
import numpy as np
from measure import HERE, W, display, get, init, pose, run
from PIL import Image, ImageDraw, ImageFont

tag = sys.argv[1] if len(sys.argv) > 1 else "protected"
os.environ["VARIANT"] = str(["protected", "masked", "sharper"].index(tag))
D = W / tag
D.mkdir(exist_ok=True)
fontpath = os.getenv("CJK_FONT", "/System/Library/Fonts/STHeiti Medium.ttc")
font = ImageFont.truetype(fontpath, 20)
small = ImageFont.truetype(fontpath, 16)


def frame(i, left, right, row):
    bg = Image.new("RGB", (1616, 456), (14, 22, 27))
    dr = ImageDraw.Draw(bg)
    for k, txt, ratio in [
        (0, "A   主机位 24 个视角", row["building_24"]),
        (1, "B   加入侧向与近地视角", row["building_44"]),
    ]:
        x = 8 + 800 * k
        label = "建筑覆盖   %.1f%%" % (ratio * 100.0)
        dr.rectangle((x + 3, 12, x + 6, 33), fill=(73, 207, 188))
        dr.text((x + 17, 12), txt, font=font, fill="white")
        dr.text((x + 780, 12), label, font=font, anchor="rt", fill=(166, 213, 220))
    dr.text(
        (12, 403),
        "独立机位  ·  空街重投影    /    橙红为缺失立面，深蓝为其他缺失表面",
        font=small,
        fill=(180, 202, 211),
    )
    dr.text(
        (12, 431),
        "沿用原片世界时间，检查建筑覆盖，不含车辆与破坏层。",
        font=small,
        fill=(180, 202, 211),
    )
    dr.text(
        (1594, 412),
        f"{51 + i / 24:06.3f} s   /   {i + 1:02} · 96",
        font=font,
        fill="white",
        anchor="rt",
    )
    canvas = cv.cvtColor(np.asarray(bg), cv.COLOR_RGB2BGR)
    for k, pic in enumerate((left, right)):
        x = 8 + 800 * k
        canvas[48:396, x : x + 796] = cv.resize(
            pic, (796, 348), interpolation=cv.INTER_AREA
        )
    return np.ascontiguousarray(canvas)


def probe(i, out, b, valid):
    # Compare the same samples of static geometry after reprojection.
    h = cv.cvtColor(out[:, :, 3:].copy(), cv.COLOR_BGR2GRAY)
    valid = cv.erode((b & valid).astype("uint8"), np.ones((9, 9), "uint8")) > 0
    lap = cv.Laplacian(h, cv.CV_32F)
    return (
        h,
        valid,
        get("dolly", i)[1],
        pose("dolly", i),
        round(float(np.mean(abs(lap[valid]))), 3),
    )


def drift(prev, cur):
    h, valid, z, (M, f), _ = prev
    new, vm, z2, (M2, f2), _ = cur
    y, x = np.where(valid[::4, ::4])
    y = y * 4 + 80
    x = x * 4
    P = np.stack(((x - 639.5) / f, (359.5 - y) / f, -np.ones(len(y))), axis=1)
    q = ((P * z[y, x, None]) @ M[:3, :3].T + M[:3, 3] - M2[:3, 3]) @ M2[:3, :3]
    d = -q[:, 2]
    u = 639.5 + f2 * q[:, 0] / d
    v = 359.5 - f2 * q[:, 1] / d
    ux = np.clip(np.rint(u).astype(int), 0, 1279)
    vy = np.clip(np.rint(v).astype(int), 80, 639)
    mask = (
        (u >= 5)
        & (u < 1275)
        & (v >= 85)
        & (v < 635)
        & vm[vy - 80, ux]
        & (abs(z2[vy, ux] - d) < 0.2)
    )
    val = cv.remap(
        new,
        u[mask, None].astype("f"),
        (v[mask, None] - 80).astype("f"),
        cv.INTER_LINEAR,
    ).ravel()
    return round(
        float(np.mean(abs(h[y[mask] - 80, x[mask]].astype("f") - val))), 3
    ), int(mask.sum())


def runall():
    tic = time.monotonic()
    inputs = init()
    proc = subprocess.Popen(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            "-f",
            "rawvideo",
            "-r",
            "24",
            "-pix_fmt",
            "bgr24",
            "-s",
            "1616x456",
            "-i",
            "-",
            "-vf",
            "scale=out_color_matrix=bt709,format=yuv420p",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-vcodec",
            "libx264",
            "-threads",
            "2",
            "-crf",
            "14",
            "-preset",
            "fast",
            "-movflags",
            "+faststart",
            str(D / "novel.mp4"),
        ],
        stdin=subprocess.PIPE,
    )
    rows = []
    prev = None
    for i in range(96):
        a = run(inputs, "dolly", i)
        row = a[-1]
        rows.append(row)
        cur = probe(i, a[0], a[2], a[4])
        row["laplacian_abs"] = cur[-1]
        if prev is not None:
            row["reprojection_mae"], row["samples"] = drift(prev, cur)
        prev = cur
        l, r = display(*a[:-1])
        proc.stdin.write(frame(i, l, r, row).tobytes())
        if i in [0, 14, 28, 49, 72, 95]:
            cv.imwrite(
                str(D / f"new-{i:02}.jpg"),
                np.hstack(
                    [
                        cv.resize(v, (640, 280), interpolation=cv.INTER_AREA)
                        for v in (l, r)
                    ]
                ),
            )
            x = run(inputs, "low", i)
            cv.imwrite(
                str(D / f"low-{i:02}.jpg"),
                np.hstack(
                    [
                        cv.resize(v, (640, 280), interpolation=cv.INTER_AREA)
                        for v in display(*x[:-1])
                    ]
                ),
            )
        if not i % 16:
            print(i, round(time.monotonic() - tic, 1), flush=True)
    proc.stdin.close()
    assert proc.wait() == 0
    film = D / "novel.mp4"
    c = cv.VideoCapture(str(film))
    assert int(c.get(cv.CAP_PROP_FPS)) == 24
    hashes = []
    while True:
        ok, f = c.read()
        if not ok:
            break
        hashes.append(hashlib.sha256(f.tobytes()).hexdigest())
    assert len(hashes) == 96 and len(set(hashes)) == 96
    c.release()

    def summarize(rows):
        return {
            name: {
                "mean": round(float(np.mean([r[name] for r in rows])), 6),
                "min": min(r[name] for r in rows),
                "max": max(r[name] for r in rows),
            }
            for name in rows[0]
            if name not in ("frame", "camera", "building_px")
        }

    report = {
        "source": "Switchyard 51 <= t < 55, new static street camera",
        "fps": 24,
        "frames": len(hashes),
        "unique_frames": len(set(hashes)),
        "sha256": hashlib.sha256(film.read_bytes()).hexdigest(),
        "elapsed_s": round(time.monotonic() - tic, 2),
        "variant": tag,
        "summary": summarize(rows),
        "per_frame": rows,
    }
    report["reprojection_mae"] = round(
        float(np.mean([t["reprojection_mae"] for t in rows[1:]])), 4
    )
    print(report["summary"])
    (HERE / (tag + ".json")).write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    runall()

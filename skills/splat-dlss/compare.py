"""Measure and encode the original films with DLSS SR, DLAA and same-filter spatial controls."""

import sys, re, json, subprocess
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import cv2
import imageio_ffmpeg
from input import CUTS, HIRES
from studio import CREDIT

cv2.setNumThreads(1)
D = Path("result")
L = D / "logs"
S = D / "shots"
W, H = 1920, 960
NAMES = [
    "original_lanczos",
    "original_dlss",
    "matched_lanczos",
    "matched_dlss",
    "dlaa",
    "native",
]
MAPPING = {"original_dlss": "frames", "matched_dlss": "matched", "dlaa": "dlaa"}


def save(obj, dest):
    dest.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    )


def byte(x):
    return np.uint8(np.clip(x + 0.5, 0, 255))


def load(name, i):
    n = f"{i:03d}"
    if name in MAPPING:
        f = Path(MAPPING[name]) / (n + ".out")
        a = np.fromfile(f, dtype="<f2").reshape(H, W, 4)[:, :, 2::-1].astype("f")
        assert np.isfinite(a).all(), (name, i)
        return byte(a * 255)
    if name.endswith("_lanczos"):
        d = "matched" if name.startswith("matched") else "frames"
        return cv2.resize(
            cv2.imread(f"{d}/{n}.plain.png"), (W, H), interpolation=cv2.INTER_LANCZOS4
        )
    return cv2.imread(f"frames/{n}.{name}.png")


def lum(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def psnr(a, b):
    return float(cv2.PSNR(a, b))


def ssim(x, y):
    x, y = lum(x).astype("f"), lum(y).astype("f")

    def g(a):
        return cv2.GaussianBlur(a, (11, 11), 1.5)

    mx, my = g(x), g(y)
    vx, vy = g(x * x) - mx * mx, g(y * y) - my * my
    cov = g(x * y) - mx * my
    return float(
        np.mean(
            ((2 * mx * my + 6.5025) * (2 * cov + 58.5225))
            / ((mx * mx + my * my + 6.5025) * (vx + vy + 58.5225))
        )
    )


def crop_center(i):
    if i < 48:
        return (950, 490)
    if i < 72:
        return (905, 495)
    if i < 101:
        return (1010, 480)
    if i < 146:
        return (1306, 490)
    if i < 168:
        return (976, 512)
    if i < 207:
        return (890, 505)
    if i < 244:
        return (942, 505)
    if i < 273:
        return (1030, 505)
    return (992, 488)


def metric_block(span):
    start, end = span
    prev = {}
    rows = []
    for i in range(start, end):
        native = load("native", i)
        gl = lum(native).astype(np.int16)
        ss = load("ssaa", i) if i in HIRES else None
        sample = {"i": i, "shot_start": i in CUTS}
        if i == start and i not in CUTS:
            last = lum(load("native", i - 1)).astype(np.int16)
            prev = {
                name: lum(load(name, i - 1)).astype(np.int16) - last for name in NAMES
            }
        for name in NAMES:
            img = load(name, i) if name != "native" else native
            diff = lum(img).astype(np.int16) - gl
            record = {"mae": float(np.abs(diff).mean())}
            if name != "native":
                record["psnr_to_native"] = psnr(img, native)
            if ss is not None:
                record["ssaa_psnr"] = psnr(img, ss)
                record["ssaa_ssim_y"] = ssim(img, ss)
            if i not in CUTS:
                record["temporal_error"] = float(np.abs(diff - prev[name]).mean())
            prev[name] = diff
            sample[name] = record
            if i in (35, 84, 116, 190, 230, 282, 346):
                x, y = crop_center(i)
                piece = img[y - 143 : y + 143, x - 302 : x + 302]
                cv2.imwrite(str(S / f"{i:03d}-{name}.png"), piece)
        if ss is not None:
            x, y = crop_center(i)
            cv2.imwrite(
                str(S / f"{i:03d}-ssaa.png"), ss[y - 143 : y + 143, x - 302 : x + 302]
            )
        rows.append(sample)
    return rows


def metrics():
    rows = []
    with ProcessPoolExecutor(6) as pool:
        for batch in pool.map(metric_block, [(i, i + 20) for i in range(0, 360, 20)]):
            rows.extend(batch)
    assert [r["i"] for r in rows] == list(range(360))
    save(rows, L / "metrics.json")
    report = {}
    for tag, subset in [("all", rows), ("harbor", rows[:168]), ("night", rows[168:])]:
        report[tag] = {}
        for name in NAMES:
            tmp = {}
            for key in [
                "psnr_to_native",
                "ssaa_psnr",
                "ssaa_ssim_y",
                "mae",
                "temporal_error",
            ]:
                vals = [r[name][key] for r in subset if key in r[name]]
                if vals:
                    tmp[key] = round(float(np.mean(vals)), 5)
            report[tag][name] = tmp
    summary = {}
    for root, log in [("frames", "full"), ("matched", "matched"), ("dlaa", "dlaa")]:
        data = json.loads((Path(root) / "input.json").read_text())
        stats = data["frames"]
        assert len(stats) == 360
        save(data, L / (root + "-input.json"))
        lines = Path(log + ".log").read_text().splitlines()
        pattern = r"^(vulkan_devices=|device\[|feature_requirements|dlss_available|optimal mode|feature_create|frame=)"
        clean = [x for x in lines if re.match(pattern, x)]
        (L / (root + "-ngx.log")).write_text("\n".join(clean) + "\n")
        f = [s for s in clean if s.startswith("frame=")]
        assert len(f) == 360 and all(
            f"stem={i:03d}" in v and "ngx=0x1" in v for i, v in enumerate(f)
        )
        assert [i for i, v in enumerate(f) if "reset=1" in v] == CUTS[:-1]
        t = np.array([float(s.split("gpu_wait_ms=")[1]) for s in f])
        r = {
            "workers": data["workers"],
            "capture_wall": data["seconds"],
            "missing": sum(x["missing"] for x in stats),
            "low_or_native_ms": 1000 * np.median([v["input"] for v in stats]),
            "ngx_median_ms": float(np.median(t)),
            "ngx_p95_ms": float(np.percentile(t, 95)),
            "ngx_sum_s": float(t.sum() / 1000),
            "cuts": CUTS[:-1],
        }
        if "native" in stats[0]:
            r.update(
                native_ms=1000 * np.median([v["native"] for v in stats]),
                low_plain_ms=1000 * np.median([v["low_plain"] for v in stats]),
                native_missing=sum(v["ref_missing"] for v in stats),
            )
        if "plain_matched" in stats[0]:
            r.update(
                matched_spatial_median_ms=1000
                * np.median([v["plain_matched"] for v in stats]),
                matched_spatial_missing=sum(v["plain_missing"] for v in stats),
            )
        summary[root] = r
    report["runtime"] = summary
    report["improved_frames"] = sum(
        a["matched_dlss"]["psnr_to_native"] > a["matched_lanczos"]["psnr_to_native"]
        for a in rows
    )
    report["improved_ssaa"] = sum(
        a["matched_dlss"]["ssaa_psnr"] > a["matched_lanczos"]["ssaa_psnr"]
        for a in rows
        if a["i"] in HIRES
    )
    save(report, L / "summary.json")
    print(json.dumps(report, indent=2))


def grade(img, i):
    pic = img.astype("f") / 255
    if i < 168:
        bloom = cv2.GaussianBlur(np.clip(pic - 0.77, 0, 0.23), (0, 0), 7.73)
        fade = 0.5 + 0.5 * np.cos(np.pi * max(0, i - 158) / 10)
        return byte(((pic - 0.31) * 1.023 + 0.307 + bloom * 0.16) * fade * 255)
    bloom = cv2.GaussianBlur(np.maximum(0, pic - 0.61), (0, 0), 9.675)
    fade = 0.5 + 0.5 * np.cos(np.pi * max(0, i - 347) / 13.0)
    return byte(((pic - 0.22) * 1.054 + 0.215 + 0.247 * bloom) * fade * 255)


def panel(i):
    x, y = crop_center(i)
    v = np.full((H, W, 3), (23, 20, 18), np.uint8)
    for j, (name, title) in enumerate(
        [
            ("matched_lanczos", "LANCZOS  /  1280"),
            ("matched_dlss", "DLSS QUALITY  /  1280"),
            ("dlaa", "DLAA  /  1920"),
        ]
    ):
        img = load(name, i)
        left = j * 640
        top = np.clip(y - 432, 0, H - 864)
        v[70:934, left : left + 640] = img[top : top + 864, x - 320 : x + 320]
        col = (127, 224, 229) if j == 1 else (218, 222, 226)
        cv2.putText(
            v,
            title,
            (left + 24, 43),
            cv2.FONT_HERSHEY_DUPLEX,
            0.89,
            col,
            1,
            cv2.LINE_AA,
        )
        cv2.line(v, (left, 64), (left + 639, 64), col, 2)
        if j:
            v[:, left - 1 : left + 1] = 19
    cv2.putText(
        v,
        f"{i // 24:02d}:{i % 24:02d}",
        (1812, 954),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        (204, 207, 211),
        1,
        cv2.LINE_AA,
    )
    return v


def encode(which):
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    proc = subprocess.Popen(
        [
            exe,
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pixel_format",
            "bgr24",
            "-video_size",
            "1920x960",
            "-framerate",
            "24",
            "-i",
            "-",
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-metadata",
            "comment=" + CREDIT,
            "-threads",
            "5",
            "-c:v",
            "libx264",
            "-crf",
            "14",
            "-preset",
            "fast",
            "-movflags",
            "+faststart",
            str(D / (which + ".mp4")),
        ],
        stdin=subprocess.PIPE,
    )
    try:
        for i in range(360):
            frame = panel(i) if which == "comparison" else grade(load(which, i), i)
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
    if rc:
        raise RuntimeError(which)
    print("encoded", which, flush=True)


if __name__ == "__main__":
    for folder in (L, S):
        folder.mkdir(exist_ok=True, parents=True)
    if "metrics" in sys.argv:
        metrics()
    args = [n for n in sys.argv if n in NAMES + ["comparison"]]
    if args:
        with ProcessPoolExecutor(min(4, len(args))) as pool:
            list(pool.map(encode, args))

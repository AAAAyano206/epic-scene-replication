"""Finish the rendered film in display space. No synthesis of in-between frames."""

import argparse, hashlib, subprocess, os, json
from pathlib import Path
import cv2
import numpy as np
from sequence import OUT, COUNT, TMP, LOG

cv2.setNumThreads(2)


def sha(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()


def grade(rgb, index):
    # A mild shoulder, alternating halation and edge falloff; keep a neutral silver car.
    h, w = rgb.shape[:2]
    if index < 30:
        # Frame out the distant end of the set during the descending crane shot.
        cut = round(w * 0.037)
        rgb = cv2.resize(
            rgb[round(cut * 0.88) :, cut:-cut], (w, h), interpolation=cv2.INTER_LANCZOS4
        )
    y, x = np.mgrid[-1 : 1 : complex(h), -1 : 1 : complex(w)].astype("f")
    bgr = rgb.astype("f") / 255
    y709 = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    smooth = cv2.GaussianBlur(bgr, (0, 0), 1.22)
    bgr += 0.255 * (bgr - smooth)
    bgr = 0.96 * bgr + 0.04 * y709[:, :, None]
    shadows = np.clip((0.70 - y709) / 0.69, 0, 1)[:, :, None]
    grade = np.array([1.012, 1.018, 0.994], dtype="f") * bgr
    grade += (1 - shadows) * np.array(
        [-0.012, -0.006, 0.006], dtype="f"
    ) + shadows * np.array([0.034, 0.024, 0.006], dtype="f")
    grade = (grade - 0.38) * 1.061 + 0.38
    # Keep dark paint visible at quarter tones.
    grade += (
        np.float32(0.060)
        * np.maximum(0, 1 - np.abs(y709 - 0.25) * 3.4)[:, :, None]
        * shadows
    )
    grade *= np.clip(
        1.026 - 0.067 * x * x - 0.069 * y * y - 0.015 * x * x * y * y, 0.82, 1.0
    )[:, :, None]
    high = np.clip((np.max(bgr, axis=2) - 0.72) / 0.28, 0, 1)[:, :, None] * bgr
    small = cv2.resize(high, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    broad = cv2.GaussianBlur(small, (0, 0), sigmaX=6.3, sigmaY=4.5)
    core = cv2.GaussianBlur(small, (0, 0), sigmaX=1.65, sigmaY=1.45)
    glow = cv2.resize(
        broad * 0.17 + core * 0.125, (w, h), interpolation=cv2.INTER_LINEAR
    )
    grade += glow
    rng = np.random.default_rng(43202 + index)
    grain = rng.standard_normal((h, w), dtype=np.float32)
    grade += grain[:, :, None] * 0.0045
    if index >= 377:
        grade *= 0.5 + 0.5 * np.cos(np.pi * (index - 376) / 8)
    return np.rint(np.clip(grade, 0, 1) * 255).astype("uint8")


def mux():
    target = OUT / "breakaway.mp4"
    temp = OUT / "breakaway.tmp.mp4"
    args = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-framerate",
        "24",
        "-start_number",
        "0",
        "-i",
        str(OUT / "grade/%04d.png"),
        "-i",
        str(OUT / "mix.wav"),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "15",
        "-threads",
        "4",
        "-g",
        "48",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-c:a",
        "aac",
        "-b:a",
        "256k",
        "-ar",
        "48000",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=Breakaway | 港城追逐",
        "-metadata",
        "comment=Original 3D sequence. Car Concept by Unity Fan and Khronos contributors, CC BY 4.0, adapted. Map data © OpenStreetMap contributors. Tevy CC0. Poly Haven CC0.",
        "-t",
        str(COUNT / 24),
        str(temp),
    ]
    subprocess.run(args, check=True)
    os.replace(temp, target)
    print(target, sha(target))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--partial", action="store_true")
    p.add_argument("--test", action="store_true")
    a = p.parse_args()
    folder = OUT / ("dressed" if a.test else "take")
    dest = TMP / "grade-test" if a.test else OUT / "grade"
    dest.mkdir(exist_ok=True)
    receipt = dest / "receipts.jsonl"
    previous = (
        {row["frame"]: row for row in map(json.loads, receipt.read_text().splitlines())}
        if receipt.exists()
        else {}
    )
    code = sha(__file__)
    ready = {
        r["frame"]: r
        for r in map(json.loads, (folder / "receipts.jsonl").read_text().splitlines())
    }
    pickups = OUT / "pickups"
    revised = {}
    if (pickups / "receipts.jsonl").exists() and not a.test:
        revised = {
            row["frame"]: row
            for row in map(
                json.loads, (pickups / "receipts.jsonl").read_text().splitlines()
            )
        }
        ready.update(revised)
    if not a.partial and not a.test:
        recipe = json.loads((LOG / "pickup.json").read_text())
        assert sorted(revised) == recipe["rerender"]
        assert all(row["source_sha"] == recipe["final"] for row in revised.values())
    for i in range(COUNT):
        if i not in ready:
            if a.partial or a.test:
                continue
            raise ValueError("missing frame %d" % i)
        src = (pickups if i in revised else folder) / f"{i:04d}.png"
        out = dest / src.name
        old = previous.get(i, {})
        if (
            old.get("input") == ready[i]["sha256"]
            and old.get("code") == code
            and out.is_file()
            and old.get("sha256") == sha(out)
        ):
            continue
        assert sha(src) == ready[i]["sha256"]
        pic = grade(cv2.imread(str(src)), i)
        assert cv2.imwrite(str(out), pic, [cv2.IMWRITE_PNG_COMPRESSION, 2])
        with receipt.open("a") as fp:
            print(
                json.dumps(dict(frame=i, sha256=sha(out), input=sha(src), code=code)),
                file=fp,
            )
    print("total", len(ready))
    if not a.test and not a.partial:
        mux()

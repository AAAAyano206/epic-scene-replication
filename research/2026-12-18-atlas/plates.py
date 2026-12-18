"""Conform generated empty streets to the film gate and replace only visible façades."""

import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from compare import DIR, reel

RUNTIME = DIR.parents[2] / ".runtime"
GEOM = RUNTIME / "atlas-depth"
JOBS = RUNTIME / "atlas-jobs"
LABELS = {
    "culled": "Atlas 三维高斯 · 深度剔除",
    "shutter": "Atlas 连续视角 · 匹配快门",
    "path": "Atlas 连续视角",
    "splat": "Atlas 三维高斯",
}
cv2.setNumThreads(3)


def film_frame(rgb):
    if rgb is None or rgb.shape[:2] != (720, 1280):
        raise ValueError("Unexpected gate")
    return cv2.resize(rgb[80:640], (1344, 588), interpolation=cv2.INTER_LINEAR)


def encode(out):
    return subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-y",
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
            "-i",
            str(DIR / "base.mp4"),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-map_metadata",
            "1",
            "-metadata",
            "title=Switchyard | " + out.stem,
            "-vf",
            "scale=out_color_matrix=bt709,format=yuv420p",
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-crf",
            "13",
            "-preset",
            "fast",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            str(out),
        ],
        stdin=subprocess.PIPE,
    )


def make(kind, folder):
    files = (
        sorted(folder.glob("frames_*_image.*"))
        if kind == "path"
        else [folder / f"{i:04d}.png" for i in range(96)]
    )
    rows = json.loads((GEOM / "depth-manifest.json").read_text())["items"]
    assert len(files) == len(rows) == 96 and all(p.exists() for p in files)
    source = cv2.VideoCapture(str(DIR / "base.mp4"))
    evidence = []
    with encode(DIR / (kind + ".mp4")) as out:
        for i, (file, row) in enumerate(zip(files, rows, strict=True)):
            ok, orig = source.read()
            assert ok and row["sourceFrame"] == 1224 + i
            matte = film_frame(cv2.imread(str(GEOM / row["buildingMask"]), 0))
            plate = film_frame(cv2.imread(str(file)))
            # Feather inward to keep all road, pole and action pixels outside the matte intact.
            mix = cv2.GaussianBlur(
                cv2.erode(matte, np.ones((3, 3), np.uint8)), (7, 7), 1.25
            )
            a = np.minimum(matte, mix).astype(np.float32)[:, :, None] / 255.0
            if kind in ("splat", "culled"):
                # Do not composite transparent holes as opaque black pixels.
                alpha = film_frame(cv2.imread(str(folder / "alpha" / file.name), 0))
                a *= alpha[:, :, None].astype(np.float32) / 255.0
            result = np.rint(plate * a + orig * (1.0 - a)).astype(np.uint8)
            change = cv2.absdiff(result, orig).max(axis=2)
            assert change[matte == 0].max() == 0
            evidence.append(
                [1224 + i, round(float(a.mean()), 5), int((change > 0).sum())]
            )
            out.stdin.write(result.tobytes())
        out.stdin.close()
        if out.wait():
            raise RuntimeError("FFmpeg failed")
    source.release()
    (DIR.parent / (kind + "-pixels.json")).write_text(json.dumps(evidence) + "\n")
    reel(
        DIR / (kind + ".mp4"),
        LABELS[kind] + "     /     仅替换建筑",
        DIR / ("compare-" + kind + ".mp4"),
    )


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("kind", choices=LABELS)
    arg.add_argument("--folder", type=Path)
    args = arg.parse_args()
    folders = {
        "path": JOBS / "windows-path-rgb",
        "splat": RUNTIME / "atlas-splat" / "projected",
        "culled": RUNTIME / "atlas-splat" / "culled",
        "shutter": RUNTIME / "atlas-shutter",
    }
    make(args.kind, args.folder or folders[args.kind])

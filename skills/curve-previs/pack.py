"""Validate all structure passes and package a silent 144-frame H.264 reference."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from layout import FPS, H, N, W


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("name")
    a = p.parse_args()
    d = a.folder
    name = a.name
    cv2.setNumThreads(2)
    out = d / "outputs"
    data = json.loads((d / "logs" / f"{name}-render.json").read_text())
    scene = "high" if name.startswith("high") else "chase"
    anim = json.loads((d / "logs" / f"{scene}-scene.json").read_text())
    n = data["count"]
    if [r["frame"] for r in data["rows"]] != list(range(N)):
        raise ValueError("missing frames")
    left = H
    min_margin = H
    min_area = H * W
    biggest = 0
    mins = np.ones(n) * H * W
    fingerprints = {k: hashlib.sha256() for k in ["color", "depth", "id", "edges"]}
    for i, row in enumerate(data["rows"]):
        z = None
        for layer, h in fingerprints.items():
            raw = (out / name / layer / f"{i:03d}.png").read_bytes()
            h.update(raw)
            if layer == "color":
                continue
            arr = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
            if arr.shape != (H, W):
                raise ValueError(layer)
            if layer == "id":
                sizes = np.bincount(arr.ravel(), minlength=n + 1)[1:]
                if (
                    len(sizes) != n
                    or np.any(sizes <= 0)
                    or sizes.tolist() != [o[5] for o in row["objects"]]
                ):
                    raise ValueError((i, sizes))
                mins = np.minimum(mins, sizes)
                if np.any((arr > 0) & (z == 0)):
                    raise ValueError("missing vehicle depth")
            if layer == "depth":
                z = arr
            if layer == "depth" and arr.dtype != np.uint16:
                raise ValueError("invalid depth")
            if layer == "edges" and np.max(arr) != 255:
                raise ValueError("no edges")
        for idx, x, y, w, h, area in row["objects"]:
            if idx == 1:
                left = min(x, left)
            min_margin = min(min_margin, x, y, W - x - w, H - y - h)
            min_area = min(min_area, area)
            biggest = max(biggest, area)
    if min_margin <= 0:
        raise ValueError(f"edge contact {min_margin}")
    video = out / f"{name}.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-framerate",
            str(FPS),
            "-i",
            str(out / name / "color" / "%03d.png"),
            "-frames:v",
            str(N),
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "16",
            "-threads",
            "4",
            "-preset",
            "veryfast",
            "-movflags",
            "+faststart",
            str(video),
        ],
        check=True,
    )
    select = "+".join(
        f"eq(n,{i})"
        for i in [0, 12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 132, 138, 140, 143]
    )
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(video),
            "-vf",
            f"select='{select}',scale=448:256,tile=3x5:padding=3",
            "-q:v",
            "2",
            "-frames:v",
            "1",
            "-update",
            "1",
            str(d / "shots" / f"{name}.jpg"),
        ],
        check=True,
    )
    info = {
        "name": name,
        "blender": anim["engine"],
        "render_seconds": data["seconds"],
        "vehicles": n,
        "min_black_left": left,
        "min_edge_margin": min_margin,
        "min_area_px": min_area,
        "min_per_actor": mins.astype(int).tolist(),
        "gap_m": [anim["frames"][i]["gap_m"] for i in [0, 72, 120, 143]],
        "min_separation_m": anim["min_separation_m"],
        "max_tire_error_m": anim["max_tire_error_m"],
        "frames": N,
        "video_sha256": digest(video),
        "blend_sha256": digest(out / f"{scene}.blend"),
        "passes": {k: h.hexdigest() for k, h in fingerprints.items()},
    }
    (d / "logs" / f"{name}-check.json").write_text(json.dumps(info, indent=2) + "\n")
    print(name, left, min_margin, min_area, info["gap_m"], round(data["seconds"], 2))


if __name__ == "__main__":
    main()

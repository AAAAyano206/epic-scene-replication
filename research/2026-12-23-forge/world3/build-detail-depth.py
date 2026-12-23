"""Add local structure contrast to W2 metric depth without changing motion."""

from __future__ import annotations

import hashlib
import json
import subprocess as sp
from pathlib import Path

import cv2 as cv
import numpy as np

HERE = Path(__file__).resolve().parent
W2 = HERE.parent / "world2" / "controls"
OUT = HERE / "controls"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cap = cv.VideoCapture(str(W2 / "depth.mp4"))
    geom = np.load(W2 / "geometry.npz")
    ids = geom["ids"]
    writer = sp.Popen([
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray",
        "-s", "1344x624", "-r", "30", "-i", "-", "-an", "-c:v", "libx264",
        "-preset", "fast", "-crf", "5", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(OUT / "depth.mp4"),
    ], stdin=sp.PIPE)
    stats = []
    for index in range(120):
        ok, image = cap.read()
        assert ok
        plane = image[:, :, 0].astype(np.float32)
        object_id = ids[index]
        # Preserve low-frequency metric depth.  Increase only existing local
        # depth gradients on the vault (2), police car (1), tow cars (3/4),
        # and cables (6).  The offsets are bounded to 6/255 of control range.
        smooth = cv.GaussianBlur(plane, (0, 0), 2.2)
        high = np.clip(plane - smooth, -6, 6)
        structural = np.isin(object_id, [1, 2, 3, 4, 6])
        enhanced = plane.copy()
        enhanced[structural] = np.clip(plane[structural] + high[structural], 0, 255)
        # Cables are sub-pixel after resizing.  A one-pixel local dilation
        # preserves their own value without inventing a new trajectory.
        cable = (object_id == 6).astype(np.uint8)
        cable_band = cv.dilate(cable, np.ones((3, 3), np.uint8)) > 0
        cable_value = cv.dilate(enhanced.astype(np.uint8), np.ones((3, 3), np.uint8))
        enhanced[cable_band] = np.maximum(enhanced[cable_band], cable_value[cable_band])
        frame = np.rint(enhanced).astype(np.uint8)
        assert writer.stdin is not None
        writer.stdin.write(frame.tobytes())
        stats.append({"frame": index, "changed_pixels": int(np.count_nonzero(frame != plane)), "cable_pixels": int(cable.sum())})
    cap.release()
    assert writer.stdin is not None
    writer.stdin.close()
    assert writer.wait() == 0
    path = OUT / "depth.mp4"
    (OUT / "measurements.json").write_text(json.dumps({
        "parent_sha256": hashlib.sha256((W2 / "depth.mp4").read_bytes()).hexdigest(),
        "only_change": "bounded local contrast of existing depth and one-pixel cable-band preservation",
        "maximum_control_offset": 6,
        "output_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "frames": stats,
    }, indent=2) + "\n")
    print(hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()

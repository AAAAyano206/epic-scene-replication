#!/usr/bin/env python3
"""Draw the exported structure target over the corresponding 3-D plate."""

from pathlib import Path
import subprocess as sp

import cv2 as cv
import numpy as np

cv.setNumThreads(1)
HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "2026-12-22-bearing/refit/base-120.mp4"


def main() -> None:
    data = np.load(HERE / "target.npz", allow_pickle=False)
    occlusion = np.load(HERE / "occlusion.npz", allow_pickle=False)
    uv, edge = data["uv"], data["edge"]
    visible, edge_visible = occlusion["visibility"], occlusion["edge_visibility"]
    cap = cv.VideoCapture(str(SOURCE))
    output = sp.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", "1344x624", "-r", "24", "-i", "-", "-an", "-threads", "2",
         "-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p", "-movflags",
         "+faststart", str(HERE / "target-overlay.mp4")],
        stdin=sp.PIPE,
    )
    try:
        for frame in range(96):
            # Read physical ticks 0, 5, 10 ... 475 from the 120 Hz plate.
            for _ in range(1 if frame == 0 else 5):
                ok, image = cap.read()
                if not ok:
                    raise RuntimeError(f"missing source frame {frame}")
            for number, (a, b) in enumerate(edge):
                pa, pb = np.rint(uv[frame, a]).astype(int), np.rint(uv[frame, b]).astype(int)
                colour = (55, 226, 255) if edge_visible[frame, number] else (150, 55, 185)
                cv.line(image, pa, pb, colour, 2 if edge_visible[frame, number] else 1, cv.LINE_AA)
            for index, point in enumerate(uv[frame]):
                if visible[frame, index]:
                    colour = (85, 255, 85) if index < 4 else (255, 175, 35)
                    cv.circle(image, np.rint(point).astype(int), 3, colour, -1, cv.LINE_AA)
                else:
                    cv.circle(image, np.rint(point).astype(int), 2, (150, 55, 185), 1, cv.LINE_AA)
            cv.putText(image, f"F{frame:02d}  physical {frame * 5:03d}", (18, 30),
                       cv.FONT_HERSHEY_SIMPLEX, .68, (245, 248, 255), 2, cv.LINE_AA)
            cv.putText(image, "mesh visible   hidden", (18, 58), cv.FONT_HERSHEY_SIMPLEX,
                       .53, (55, 226, 255), 1, cv.LINE_AA)
            output.stdin.write(np.ascontiguousarray(image).tobytes())
    finally:
        cap.release()
        output.stdin.close()
        if output.wait():
            raise RuntimeError("ffmpeg failed")


if __name__ == "__main__":
    main()

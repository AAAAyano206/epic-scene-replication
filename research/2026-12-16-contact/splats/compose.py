"""Compose the two measured DLSS views into one labelled diagnostic film."""

from __future__ import annotations

import json
import subprocess as sp
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 960, 540


def main() -> None:
    track = json.loads((HERE / "trajectory.json").read_text())["frames"]
    left = cv2.VideoCapture(str(HERE / "overhead-dlss.mp4"))
    right = cv2.VideoCapture(str(HERE / "chase-dlss.mp4"))
    assert all(int(c.get(cv2.CAP_PROP_FRAME_COUNT)) == 158 for c in (left, right))
    process = sp.Popen([
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{WIDTH * 2}x{HEIGHT}", "-r", "24", "-i", "-", "-c:v", "libx264",
        "-crf", "17", "-preset", "veryfast", "-threads", "2", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(HERE / "contact-diagnostic.mp4"),
    ], stdin=sp.PIPE)
    picks = []
    for i, state in enumerate(track):
        ok_left, a = left.read()
        ok_right, b = right.read()
        assert ok_left and ok_right
        a = cv2.resize(a, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
        b = cv2.resize(b, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
        frame = np.hstack((a, b))
        contact = "CONTACT" if state["contact"] else "CLEAR"
        colour = (55, 76, 240) if state["contact"] else (90, 220, 110)
        cv2.putText(frame, "OVERHEAD / shared world track", (24, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (244, 244, 244), 2, cv2.LINE_AA)
        cv2.putText(frame, "OBLIQUE / same material points", (WIDTH + 24, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (244, 244, 244), 2, cv2.LINE_AA)
        gap = "n/a" if state["gap_m"] is None else f"{state['gap_m']:+.3f} m"
        label = f"f{i:03d}  main {state['main_timeline_frame']}  {contact}  signed gap {gap}"
        cv2.rectangle(frame, (18, HEIGHT - 52), (730, HEIGHT - 12), (17, 20, 24), -1)
        cv2.putText(frame, label, (30, HEIGHT - 24), cv2.FONT_HERSHEY_SIMPLEX, 0.66, colour, 2, cv2.LINE_AA)
        process.stdin.write(frame.tobytes())
        if i in (0, 23, 24, 26, 29, 30, 72, 157):
            picks.append(frame.copy())
    assert not left.read()[0] and not right.read()[0]
    left.release()
    right.release()
    process.stdin.close()
    assert process.wait() == 0
    thumbs = [cv2.resize(frame, (640, 180), interpolation=cv2.INTER_AREA) for frame in picks]
    sheet = np.vstack([np.hstack(thumbs[:4]), np.hstack(thumbs[4:])])
    assert cv2.imwrite(str(HERE / "review.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])


if __name__ == "__main__":
    main()

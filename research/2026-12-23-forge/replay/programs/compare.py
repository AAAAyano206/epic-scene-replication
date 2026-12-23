#!/usr/bin/env python3
"""Build synchronized native-120 and slow comparisons against Rebar F."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
PARENT = ROOT / "research/2026-12-23-rebar/outputs/support-120.mp4"
O = HERE / "outputs"


def probe(path: Path) -> tuple[float, int, int, int]:
    capture = cv.VideoCapture(str(path))
    result = (capture.get(cv.CAP_PROP_FPS), int(capture.get(cv.CAP_PROP_FRAME_COUNT)),
              int(capture.get(cv.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv.CAP_PROP_FRAME_HEIGHT)))
    capture.release()
    return result


def main() -> None:
    candidate = O / "replay-090-120.mp4"
    assert probe(PARENT) == (120.0, 480, 1344, 624)
    assert probe(candidate) == (120.0, 480, 1344, 624)
    left, right = cv.VideoCapture(str(PARENT)), cv.VideoCapture(str(candidate))
    temporary = O / "compare-090-100.avi"
    writer = cv.VideoWriter(str(temporary), cv.VideoWriter_fourcc(*"MJPG"), 120, (1344, 354))
    frame_mae = []
    for tick in range(480):
        ok0, parent = left.read(); ok1, changed = right.read()
        assert ok0 and ok1
        frame_mae.append(float(np.mean(np.abs(parent.astype("f4") - changed.astype("f4")))))
        parent = cv.resize(parent, (672, 312), interpolation=cv.INTER_AREA)
        changed = cv.resize(changed, (672, 312), interpolation=cv.INTER_AREA)
        canvas = np.zeros((354, 1344, 3), dtype="u1")
        canvas[42:] = np.hstack([parent, changed])
        cv.putText(canvas, "Rebar F parent 100%", (16, 29), cv.FONT_HERSHEY_SIMPLEX, .72, (100, 222, 167), 2, cv.LINE_AA)
        cv.putText(canvas, "new full-scene replay 90%", (690, 29), cv.FONT_HERSHEY_SIMPLEX, .72, (93, 184, 244), 2, cv.LINE_AA)
        cv.putText(canvas, f"tick {tick:03d}", (1245, 29), cv.FONT_HERSHEY_SIMPLEX, .55, (230, 235, 238), 1, cv.LINE_AA)
        writer.write(canvas)
    left.release(); right.release(); writer.release()
    output = O / "compare-090-100.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(temporary), "-an",
                    "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)], check=True)
    temporary.unlink()
    for source, target in ((candidate, O / "replay-090-120-slow.mp4"),
                           (output, O / "compare-090-100-slow.mp4")):
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(source), "-an", "-c:v", "copy",
                        "-bsf:v", "setts=pts=4*PTS:dts=4*DTS:duration=4*DURATION", "-movflags", "+faststart", str(target)], check=True)
    report = {"frames": 480, "fps": 120, "duration_s": 4,
              "pixel_mae_bgr_mean": float(np.mean(frame_mae)),
              "pixel_mae_bgr_pre_contact_ticks_0_189": float(np.mean(frame_mae[:190])),
              "pixel_mae_bgr_post_contact_ticks_190_479": float(np.mean(frame_mae[190:])),
              "note": "pixel error includes physical trajectory, roof deformation, particles and deterministic encoding; it is not a realism score"}
    (HERE / "evidence" / "render-comparison.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

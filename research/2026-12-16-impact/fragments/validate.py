#!/usr/bin/env python3
"""Decode the pilot, measure pre-contact preservation and compare copied audio."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess as sp

import cv2
import numpy as np

cv2.setNumThreads(1)
HERE = Path(__file__).resolve().parent


def audio_hash(path: Path) -> str:
    process = sp.Popen(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-i", str(path),
         "-map", "0:a:0", "-c", "copy", "-f", "adts", "-"],
        stdout=sp.PIPE,
    )
    assert process.stdout is not None
    digest = hashlib.sha256()
    while block := process.stdout.read(1024 * 1024):
        digest.update(block)
    if process.wait() != 0:
        raise RuntimeError(f"audio decode failed for {path.name}")
    return digest.hexdigest()


def main() -> None:
    config = json.loads((HERE / "calibration.json").read_text())
    source = (HERE / config["input"]).resolve()
    output = (HERE / config["output"]).resolve()
    left = cv2.VideoCapture(str(source), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    right = cv2.VideoCapture(str(output), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    if not left.isOpened() or not right.isOpened():
        raise RuntimeError("cannot open comparison videos")
    frames = int(left.get(cv2.CAP_PROP_FRAME_COUNT))
    if int(right.get(cv2.CAP_PROP_FRAME_COUNT)) != frames:
        raise RuntimeError("frame count changed")
    contact = int(config["contact_frame"])
    pre_psnr: list[float] = []
    post_difference: list[float] = []
    for index in range(frames):
        ok_a, a = left.read()
        ok_b, b = right.read()
        if not ok_a or not ok_b:
            raise RuntimeError(f"decode ended at frame {index}")
        if index < contact:
            pre_psnr.append(float(cv2.PSNR(a, b)))
        else:
            post_difference.append(float(np.abs(a.astype(np.int16) - b).mean()))
    left.release()
    right.release()
    source_audio = audio_hash(source)
    output_audio = audio_hash(output)
    report = {
        "frames": frames,
        "contact_frame": contact,
        "precontact_min_psnr_db": round(min(pre_psnr), 4),
        "precontact_mean_psnr_db": round(float(np.mean(pre_psnr)), 4),
        "postcontact_peak_mean_absolute_difference": round(max(post_difference), 4),
        "audio_sha256": source_audio,
        "audio_unchanged": source_audio == output_audio,
    }
    if report["precontact_min_psnr_db"] < 38.0:
        raise RuntimeError("pre-contact transcode quality is too low")
    if report["postcontact_peak_mean_absolute_difference"] < 0.02:
        raise RuntimeError("fragment overlay is not measurable")
    if not report["audio_unchanged"]:
        raise RuntimeError("audio packet stream changed")
    (HERE / "outputs" / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

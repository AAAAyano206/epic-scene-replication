#!/usr/bin/env python3
"""Decode every delivered frame and write technical acceptance evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np


EXPECTED = {
    "film.mp4": {"fps": 24, "frames": 1440, "seconds": 60.0},
    "turn.mp4": {"fps": 48, "frames": 384, "seconds": 8.0},
    "quarter.mp4": {"fps": 24, "frames": 768, "seconds": 32.0},
}
BASE = Path(__file__).resolve().parent


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def ffprobe(path: Path, ffprobe_binary: str) -> dict:
    command = [
        ffprobe_binary,
        "-v",
        "error",
        "-count_frames",
        "-show_entries",
        "format=duration:stream=index,codec_type,codec_name,width,height,pix_fmt,avg_frame_rate,nb_read_frames,sample_rate,channels",
        "-of",
        "json",
        str(path),
    ]
    return json.loads(subprocess.check_output(command, text=True))


def make_contact_sheet(frames: list[np.ndarray], labels: list[str], destination: Path) -> None:
    height = 190
    tiles = []
    for frame, label in zip(frames, labels):
        width = round(frame.shape[1] * height / frame.shape[0])
        tile = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
        cv2.rectangle(tile, (0, height - 28), (width, height), (0, 0, 0), -1)
        cv2.putText(tile, label, (9, height - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (235, 235, 235), 1, cv2.LINE_AA)
        tiles.append(tile)
    sheet = np.concatenate(tiles, axis=1)
    destination.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(destination), sheet, [cv2.IMWRITE_JPEG_QUALITY, 94])


def inspect_video(path: Path, expectation: dict, contact_path: Path | None = None) -> dict:
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise ValueError(f"could not open {path}")
    decoded = 0
    exact_duplicates = []
    previous_hash = None
    samples: dict[int, np.ndarray] = {}
    sample_at = {
        0,
        expectation["frames"] // 4,
        expectation["frames"] // 2,
        expectation["frames"] * 3 // 4,
        expectation["frames"] - 1,
    }
    width = height = None
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        height, width = frame.shape[:2]
        digest = hashlib.blake2s(frame.tobytes(), digest_size=16).digest()
        if digest == previous_hash:
            exact_duplicates.append(decoded)
        previous_hash = digest
        if decoded in sample_at:
            samples[decoded] = frame.copy()
        decoded += 1
    measured_fps = capture.get(cv2.CAP_PROP_FPS)
    capture.release()
    if contact_path is not None and samples:
        ordered = sorted(samples)
        make_contact_sheet(
            [samples[index] for index in ordered],
            [f"{index / expectation['fps']:.2f}s  f{index}" for index in ordered],
            contact_path,
        )
    return {
        "decoded_frames": decoded,
        "expected_frames": expectation["frames"],
        "measured_fps": measured_fps,
        "expected_fps": expectation["fps"],
        "width": width,
        "height": height,
        "consecutive_exact_duplicates": exact_duplicates,
        "passed": (
            decoded == expectation["frames"]
            and abs(measured_fps - expectation["fps"]) < 0.001
            and not exact_duplicates
            and width is not None
            and width % 2 == 0
            and height is not None
            and height % 2 == 0
        ),
    }


def check_audio(probe: dict) -> dict:
    streams = [stream for stream in probe.get("streams", []) if stream.get("codec_type") == "audio"]
    if len(streams) != 1:
        return {"passed": False, "reason": f"expected one audio stream, got {len(streams)}"}
    stream = streams[0]
    return {
        "codec": stream.get("codec_name"),
        "sample_rate": int(stream.get("sample_rate", 0)),
        "channels": stream.get("channels"),
        "passed": int(stream.get("sample_rate", 0)) == 48000 and stream.get("channels") == 2,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=BASE / "outputs")
    parser.add_argument("--log", type=Path, default=BASE / "logs" / "delivery.json")
    parser.add_argument("--shots", type=Path, default=BASE / "shots")
    parser.add_argument("--ffprobe", default="ffprobe")
    args = parser.parse_args()
    result = {"deliveries": {}, "passed": True}
    for name, expected in EXPECTED.items():
        path = args.output_dir / name
        if not path.is_file():
            raise FileNotFoundError(path)
        probe = ffprobe(path, args.ffprobe)
        decoded = inspect_video(path, expected, args.shots / f"{path.stem}-contact.jpg")
        duration = float(probe["format"]["duration"])
        duration_ok = abs(duration - expected["seconds"]) <= 1.0 / expected["fps"]
        audio = check_audio(probe)
        passed = decoded["passed"] and duration_ok and audio["passed"]
        result["deliveries"][path.stem] = {
            "path": str(path),
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
            "duration": duration,
            "expected_duration": expected["seconds"],
            "duration_passed": duration_ok,
            "decode": decoded,
            "audio": audio,
            "probe": probe,
            "passed": passed,
        }
        result["passed"] = result["passed"] and passed
    args.log.parent.mkdir(parents=True, exist_ok=True)
    args.log.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

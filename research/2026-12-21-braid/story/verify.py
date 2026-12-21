"""Decode the delivered cut and verify cadence, chapter boundaries and audio."""
from __future__ import annotations

import hashlib
import json
import subprocess as sp
import sys
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "story"


def probe(path: Path) -> dict:
    return json.loads(
        sp.check_output(
            [
                "ffprobe", "-v", "error", "-show_entries",
                "format=duration,size:stream=codec_type,codec_name,width,height,avg_frame_rate,nb_frames,sample_rate,channels",
                "-of", "json", str(path),
            ]
        )
    )


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_frame(path: Path, index: int, crop: bool = False) -> np.ndarray:
    cap = cv.VideoCapture(str(path), cv.CAP_FFMPEG, [cv.CAP_PROP_N_THREADS, 2])
    assert cap.isOpened(), path
    cap.set(cv.CAP_PROP_POS_FRAMES, index)
    ok, frame = cap.read()
    cap.release()
    assert ok, (path, index)
    if crop and frame.shape[0] == 624:
        frame = frame[18:606]
    return frame


def main() -> None:
    output, prelude, chapter = map(Path, sys.argv[1:4])
    meta = probe(output)
    video = next(row for row in meta["streams"] if row["codec_type"] == "video")
    audio = next(row for row in meta["streams"] if row["codec_type"] == "audio")
    assert video["avg_frame_rate"] == "24/1"
    assert int(video["nb_frames"]) == 7200
    assert (int(video["width"]), int(video["height"])) == (1344, 588)
    assert audio["sample_rate"] == "48000" and int(audio["channels"]) == 2
    assert abs(float(meta["format"]["duration"]) - 300.0) < 0.002

    # Compare decoded pictures near both sides of the replacement boundary.
    checks = []
    for delivered, source, source_index, crop in [
        (0, prelude, 0, False),
        (5679, prelude, 5679, False),
        # The first 2.7 seconds carry a location/time card. Check the first
        # clean post-card picture against the replaceable chapter instead.
        (5745, chapter, 65, True),
        (7199, chapter, 1519, True),
    ]:
        got = read_frame(output, delivered)
        wanted = read_frame(source, source_index, crop)
        error = float(cv.absdiff(got, wanted).mean())
        assert error < 3.0, (delivered, error)
        checks.append({"delivered": delivered, "source": str(source), "source_frame": source_index, "mean_abs_error": error})

    # Decode the complete delivery and reject adjacent repeated frames.  This is
    # a cadence check. It cannot establish narrative or photorealism.
    cap = cv.VideoCapture(str(output), cv.CAP_FFMPEG, [cv.CAP_PROP_N_THREADS, 2])
    adjacent_equal = []
    samples = []
    previous = None
    for index in range(7200):
        ok, frame = cap.read()
        assert ok, index
        digest = hashlib.sha256(frame).digest()
        if digest == previous:
            adjacent_equal.append(index)
        previous = digest
        if index in [0, 720, 1440, 2160, 2880, 3600, 4320, 5040, 5679, 5680, 5745, 6000, 6600, 7199]:
            samples.append((index, cv.resize(frame, (448, 196), interpolation=cv.INTER_AREA)))
    assert not cap.read()[0]
    cap.release()
    assert not adjacent_equal, adjacent_equal[:20]

    while len(samples) % 4:
        samples.append(samples[-1])
    rows = []
    for index, frame in samples:
        cv.putText(frame, f"{index / 24:.3f}s / {index}", (8, 22), cv.FONT_HERSHEY_SIMPLEX, .58, (15, 215, 255), 1, cv.LINE_AA)
    for offset in range(0, len(samples), 4):
        rows.append(np.hstack([frame for _, frame in samples[offset:offset + 4]]))
    cv.imwrite(str(EVIDENCE / "delivery.jpg"), np.vstack(rows), [cv.IMWRITE_JPEG_QUALITY, 92])

    report = {
        "file": str(output),
        "sha256": sha(output),
        "duration_seconds": float(meta["format"]["duration"]),
        "frames": 7200,
        "fps": 24,
        "adjacent_duplicate_frames": adjacent_equal,
        "chapter_boundary_frame": 5680,
        "chapter_boundary_seconds": 5680 / 24,
        "chapter_card": "与此同时 · 东口检查站, frames 5680–5744",
        "decoded_source_checks": checks,
        "sources": [
            {"file": str(prelude), "sha256": sha(prelude), "frames_used": [0, 5680]},
            {"file": str(chapter), "sha256": sha(chapter), "frames_used": [0, 1520]},
        ],
        "limits": "Cadence and source identity only. This check does not establish narrative continuity, physical correctness, or photorealism.",
    }
    (EVIDENCE / "delivery.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"frames": report["frames"], "duration": report["duration_seconds"], "duplicate": len(adjacent_equal), "sha256": report["sha256"]}))


if __name__ == "__main__":
    main()

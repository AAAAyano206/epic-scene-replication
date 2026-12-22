#!/usr/bin/env python3
"""Hash G0 public evidence and verify each video stream."""

from __future__ import annotations

import hashlib
import json
import subprocess as sp
from pathlib import Path

import cv2 as cv

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    records = {}
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        if path == ROOT / "evidence/files.json":
            continue
        item = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "bytes": path.stat().st_size,
        }
        if path.suffix == ".mp4":
            stream = json.loads(
                sp.check_output(
                    [
                        "ffprobe", "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=codec_name,width,height,avg_frame_rate,nb_frames:format=duration",
                        "-of", "json", str(path),
                    ]
                )
            )
            item.update(stream["streams"][0])
            item["duration"] = stream["format"]["duration"]
            cap = cv.VideoCapture(str(path))
            count = 0
            while cap.grab():
                count += 1
            cap.release()
            assert count == int(item["nb_frames"])
        records[str(path.relative_to(ROOT))] = item
    (ROOT / "evidence/files.json").write_text(json.dumps(records, indent=2) + "\n")
    print(f"checked {len(records)} files")


if __name__ == "__main__":
    main()

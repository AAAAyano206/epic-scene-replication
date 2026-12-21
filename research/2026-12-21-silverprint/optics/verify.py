#!/usr/bin/env python3
"""Verify public videos and write their reproducible media manifest."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def probe(path: Path) -> dict:
    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
            "-show_entries", "stream=width,height,r_frame_rate,nb_read_frames:format=duration",
            "-of", "json", str(path),
        ]
    )
    return json.loads(raw)


def main() -> None:
    result = {}
    for path in sorted((ROOT / "outputs").glob("*.mp4")):
        data = probe(path)
        stream = data["streams"][0]
        assert stream["r_frame_rate"] == "24/1", path
        assert int(stream["nb_read_frames"]) == 96, path
        assert float(data["format"]["duration"]) == 4.0, path
        hashes = subprocess.check_output(
            ["ffmpeg", "-v", "error", "-xerror", "-threads", "2", "-i", str(path), "-f", "framemd5", "-"],
            text=True,
        )
        frame_hashes = [line.rsplit(",", 1)[-1].strip() for line in hashes.splitlines() if not line.startswith("#")]
        assert len(frame_hashes) == 96 and len(set(frame_hashes)) == 96, path
        result[path.name] = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "width": int(stream["width"]),
            "height": int(stream["height"]),
            "fps": 24,
            "frames": 96,
            "duration_seconds": 4.0,
            "distinct_decoded_frames": len(set(frame_hashes)),
        }
        print(path.name, result[path.name])
    (ROOT / "evidence" / "files.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()

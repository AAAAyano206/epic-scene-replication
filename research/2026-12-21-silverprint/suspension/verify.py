#!/usr/bin/env python3
"""Verify experiment reports and playable-media structure."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path


HERE = Path(__file__).resolve().parent
EXPECTED = {
    "coupled-120.mp4": "91e9d860315213b18fdf0d4a58cb2bfc0875c6d6496f5b4b3758ab784aee9823",
    "coupled.mp4": "1d6d70256e6a598c80eaf05d8b774d855e97fe4bc317d038b06fea761900c72f",
    "diagnostic.mp4": "6672a5393bac216640cd91edc7e3337fcd862b35acf7002dc142aa6867d4fec8",
}


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def probe(path: Path) -> dict:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "stream=width,height,r_frame_rate,nb_frames:format=duration",
            "-of", "json", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def main() -> None:
    solve = json.loads((HERE / "report.json").read_text())
    shader = json.loads((HERE / "shader-clearance.json").read_text())
    assert solve["status"] == "pass"
    assert solve["vehicle_feedback"]["changes_vehicle_pose"]
    assert solve["curb_feedback"]["changes_curb_pose"]
    assert shader["status"] == "pass"
    assert shader["left_lock"]["status"] == "pass"
    expected_media = {
        "coupled-120.mp4": (1344, 624, "120/1", 480, 4.0),
        "coupled.mp4": (1344, 624, "24/1", 96, 4.0),
        "diagnostic.mp4": (1920, 1080, "24/1", 96, 4.0),
    }
    results = {}
    for name, expected in expected_media.items():
        path = HERE / name
        info = probe(path)
        stream = info["streams"][0]
        actual = (
            stream["width"], stream["height"], stream["r_frame_rate"],
            int(stream["nb_frames"]), float(info["format"]["duration"]),
        )
        assert actual == expected, (name, actual, expected)
        actual_hash = digest(path)
        assert actual_hash == EXPECTED[name], (name, actual_hash, EXPECTED[name])
        results[name] = {"media": actual, "sha256": actual_hash}
    print(json.dumps({"status": "pass", "media": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

"""Verify the fixed G44 delivery set and write reproducible media evidence."""
from __future__ import annotations

import hashlib
import json
import subprocess as sp
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
EVIDENCE = ROOT / "evidence" / "delivery.json"
EXPECTED = {
    "weak-120.mp4": (1344, 624, 120.0, 480),
    "strong-120.mp4": (1344, 624, 120.0, 480),
    "surface-120.mp4": (1344, 624, 120.0, 480),
    "weak.mp4": (1344, 624, 24.0, 96),
    "strong.mp4": (1344, 624, 24.0, 96),
    "surface.mp4": (1344, 624, 24.0, 96),
    "weak-slow.mp4": (1344, 624, 30.0, 480),
    "strong-slow.mp4": (1344, 624, 30.0, 480),
    "surface-slow.mp4": (1344, 624, 30.0, 480),
    "compare.mp4": (2688, 624, 24.0, 96),
    "compare-slow.mp4": (2688, 624, 30.0, 480),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def probe(path: Path) -> dict[str, object]:
    result = sp.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_frames",
            "-show_entries",
            "stream=width,height,avg_frame_rate,nb_read_frames:format=duration",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    stream = payload["streams"][0]
    numerator, denominator = map(int, stream["avg_frame_rate"].split("/"))
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "fps": numerator / denominator,
        "frames": int(stream["nb_read_frames"]),
        "duration_seconds": float(payload["format"]["duration"]),
    }


def decode(path: Path) -> None:
    sp.run(
        ["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-i", str(path), "-f", "null", "-"],
        check=True,
    )


def main() -> None:
    records = []
    for name, expected in EXPECTED.items():
        path = OUTPUTS / name
        if not path.is_file():
            raise FileNotFoundError(path)
        media = probe(path)
        actual = (media["width"], media["height"], media["fps"], media["frames"])
        if actual != expected:
            raise AssertionError(f"{name}: expected {expected}, got {actual}")
        decode(path)
        records.append(
            {
                "file": f"outputs/{name}",
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
                **media,
                "complete_decode": True,
            }
        )
    EVIDENCE.write_text(
        json.dumps(
            {
                "schema": "g44-delivery-v1",
                "silent": True,
                "files": records,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()

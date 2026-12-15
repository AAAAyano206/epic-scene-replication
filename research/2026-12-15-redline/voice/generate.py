#!/usr/bin/env python3
"""Generate isolated fictional Mandarin dialogue takes with Edge TTS.

Audio files stay under ``.runtime/redline-voice``.  The input manifest and
receipts contain only fictional dialogue, voice IDs, and reproducibility data.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.metadata
import json
import subprocess
from pathlib import Path

import edge_tts


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUTPUT = ROOT / ".runtime" / "redline-voice" / "takes"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return round(float(result.stdout), 3)


async def synthesize(entry: dict[str, str], output: Path) -> dict[str, object]:
    name = entry["id"]
    if not name.replace("-", "").isalnum():
        raise ValueError(f"Unsafe take id: {name!r}")
    mp3 = output / f"{name}.mp3"
    wav = output / f"{name}.wav"
    if mp3.exists() or wav.exists():
        raise FileExistsError(f"Refusing to overwrite existing take: {name}")

    communicator = edge_tts.Communicate(
        entry["text"],
        entry["voice"],
        rate=entry.get("rate", "+0%"),
        volume=entry.get("volume", "+0%"),
        pitch=entry.get("pitch", "+0Hz"),
    )
    await communicator.save(str(mp3))
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            "-i",
            str(mp3),
            "-ar",
            "48000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s24le",
            str(wav),
        ],
        check=True,
    )
    return {
        **entry,
        "mp3": str(mp3.relative_to(ROOT)),
        "wav": str(wav.relative_to(ROOT)),
        "mp3_sha256": sha256(mp3),
        "wav_sha256": sha256(wav),
        "duration_seconds": probe_duration(wav),
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    entries = json.loads(args.manifest.read_text())
    if not isinstance(entries, list) or not entries:
        raise ValueError("Manifest must be a non-empty JSON array")
    args.output.mkdir(parents=True, exist_ok=True)

    receipts = []
    for entry in entries:
        receipts.append(await synthesize(entry, args.output))
    receipt = {
        "engine": "edge-tts",
        "engine_version": importlib.metadata.version("edge-tts"),
        "fictional_characters": True,
        "takes": receipts,
    }
    (args.output / "receipt.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    asyncio.run(main())

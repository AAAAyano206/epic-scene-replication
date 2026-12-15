#!/usr/bin/env python3
"""Render the REDLINE dialogue ledger with installed macOS Mandarin voices."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUTPUT = ROOT / ".runtime" / "redline-voice" / "lines"

# These are stock, non-cloned voices installed on this Mac.  The older father
# and the antagonist deliberately use different speakers, not pitch-shifted
# variants of one recording.
CAST = {
    "red": {"voice": "Flo (中文（中国大陆）)", "rate": 174},
    "blue": {"voice": "Reed (中文（中国大陆）)", "rate": 181},
    "yellow": {"voice": "Sandy (中文（中国大陆）)", "rate": 187},
    "grey": {"voice": "Rocko (中文（中国大陆）)", "rate": 155},
    "dad": {"voice": "Eddy (中文（中国大陆）)", "rate": 170},
}

# Small delivery changes keep urgent calls quick and memories restrained.
# They alter pace only.  The dialogue itself stays byte-for-byte identical to
# the source ledger.
RATE_OVERRIDE = {
    "01": 165,
    "02": 168,
    "06": 150,
    "17": 157,
    "21": 153,
    "24": 166,
    "25": 188,
    "26": 186,
    "27": 151,
    "28": 163,
    "30": 194,
    "31": 151,
    "34": 193,
    "35": 196,
    "39": 196,
    "42": 162,
    "43": 158,
    "44": 158,
    "45": 178,
    "46": 164,
}


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            value.update(block)
    return value.hexdigest()


def duration(path: Path) -> float:
    output = subprocess.check_output(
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
        text=True,
    )
    return round(float(output), 3)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    rows = list(csv.reader(args.ledger.read_text().splitlines(), delimiter="\t"))
    if [row[0] for row in rows] != [f"{number:02d}" for number in range(1, 47)]:
        raise ValueError("Dialogue ledger must contain exactly lines 01 through 46")

    receipts = []
    with tempfile.TemporaryDirectory(dir=args.output.parent, prefix="system-voice-") as tmp:
        scratch = Path(tmp)
        for number, role, text in rows:
            if role not in CAST:
                raise ValueError(f"Unknown role on line {number}: {role}")
            target = args.output / f"{number}.wav"
            if target.exists():
                raise FileExistsError(f"Refusing to overwrite {target}")
            settings = CAST[role]
            rate = RATE_OVERRIDE.get(number, settings["rate"])
            intermediate = scratch / f"{number}.aiff"
            subprocess.run(
                [
                    "say",
                    "-v",
                    settings["voice"],
                    "-r",
                    str(rate),
                    "-o",
                    str(intermediate),
                    text,
                ],
                check=True,
            )
            subprocess.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-nostdin",
                    "-y",
                    "-i",
                    str(intermediate),
                    "-ar",
                    "48000",
                    "-ac",
                    "1",
                    "-c:a",
                    "pcm_s24le",
                    str(target),
                ],
                check=True,
            )
            receipts.append(
                {
                    "line": number,
                    "role": role,
                    "text": text,
                    "voice": settings["voice"],
                    "words_per_minute": rate,
                    "duration_seconds": duration(target),
                    "sha256": digest(target),
                }
            )

    (args.output / "receipt.json").write_text(
        json.dumps(
            {
                "engine": "macOS say",
                "fictional_characters": True,
                "format": "PCM signed 24-bit little-endian, 48 kHz, mono",
                "takes": receipts,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()

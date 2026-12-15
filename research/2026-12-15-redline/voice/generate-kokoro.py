#!/usr/bin/env python3
"""Generate an isolated fictional dialogue cast with Kokoro via sherpa-onnx."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import sherpa_onnx


ROOT = Path(__file__).resolve().parents[3]


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            value.update(block)
    return value.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cast", type=Path)
    parser.add_argument("--only", action="append", default=[])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    if args.manifest.suffix == ".tsv":
        if args.cast is None:
            raise ValueError("--cast is required when the manifest is a TSV ledger")
        cast = json.loads(args.cast.read_text())
        overrides = cast.get("line_speed", {})
        entries = []
        for number, role, text in csv.reader(
            args.manifest.read_text().splitlines(), delimiter="\t"
        ):
            role_config = cast["roles"][role]
            entries.append(
                {
                    "id": number,
                    "role": role,
                    "text": text,
                    "sid": role_config["sid"],
                    "speaker": role_config["speaker"],
                    "speed": overrides.get(number, role_config["speed"]),
                }
            )
        expected = [f"{number:02d}" for number in range(1, 47)]
        if [entry["id"] for entry in entries] != expected:
            raise ValueError("Dialogue ledger must contain exactly lines 01 through 46")
    else:
        entries = json.loads(args.manifest.read_text())
    if args.only:
        wanted = set(args.only)
        entries = [entry for entry in entries if entry["id"] in wanted]
        if {entry["id"] for entry in entries} != wanted:
            raise ValueError("--only contains an id absent from the manifest")
    config = sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(
            kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                model=str(args.model / "model.int8.onnx"),
                voices=str(args.model / "voices.bin"),
                tokens=str(args.model / "tokens.txt"),
                data_dir=str(args.model / "espeak-ng-data"),
                lexicon=",".join(
                    [
                        str(args.model / "lexicon-us-en.txt"),
                        str(args.model / "lexicon-zh.txt"),
                    ]
                ),
            ),
            num_threads=1,
            debug=False,
        )
    )
    if not config.validate():
        raise ValueError("Kokoro model configuration is invalid")
    tts = sherpa_onnx.OfflineTts(config)

    receipts = []
    with tempfile.TemporaryDirectory(dir=args.output, prefix="native-") as tmp:
        scratch = Path(tmp)
        for entry in entries:
            name = entry["id"]
            if not name.replace("-", "").isalnum():
                raise ValueError(f"Unsafe sample id: {name!r}")
            target = args.output / f"{name}.wav"
            if target.exists():
                raise FileExistsError(f"Refusing to overwrite {target}")
            native = scratch / f"{name}.wav"
            audio = tts.generate(
                text=entry["text"],
                sid=int(entry["sid"]),
                speed=float(entry.get("speed", 1.0)),
            )
            if not audio.samples:
                raise RuntimeError(f"No samples generated for {name}")
            sherpa_onnx.write_wave(
                filename=str(native),
                samples=audio.samples,
                sample_rate=audio.sample_rate,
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
                    str(native),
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
            seconds = round(len(audio.samples) / audio.sample_rate, 3)
            receipts.append(
                {
                    **entry,
                    "native_sample_rate": audio.sample_rate,
                    "duration_seconds": seconds,
                    "wav": str(target.resolve().relative_to(ROOT)),
                    "sha256": digest(target),
                }
            )

    (args.output / "receipt.json").write_text(
        json.dumps(
            {
                "engine": "sherpa-onnx",
                "engine_version": sherpa_onnx.__version__,
                "model": "hexgrad/Kokoro-82M-v1.1-zh, official sherpa-onnx int8 conversion",
                "license": "Apache-2.0",
                "threads": 1,
                "fictional_characters": True,
                "source_manifest": str(args.manifest.resolve().relative_to(ROOT)),
                "source_manifest_sha256": digest(args.manifest),
                "cast_manifest": (
                    str(args.cast.resolve().relative_to(ROOT)) if args.cast else None
                ),
                "cast_manifest_sha256": digest(args.cast) if args.cast else None,
                "takes": receipts,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()

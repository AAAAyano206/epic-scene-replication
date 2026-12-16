#!/usr/bin/env python3
"""Validate V9 soundtrack timing, captions, stems and decodability."""

from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUTS = HERE / "outputs"
RUNTIME = ROOT / ".runtime/structure9/sound"
RATE = 48_000
EXPECTED_SAMPLES = RATE * 300


def probe(path: Path) -> dict[str, object]:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
            "stream=sample_rate,channels,duration_ts,time_base", "-of", "json", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    stream = json.loads(result.stdout)["streams"][0]
    stream["sample_rate"] = int(stream["sample_rate"])
    stream["channels"] = int(stream["channels"])
    stream["duration_ts"] = int(stream["duration_ts"])
    return stream


def main() -> None:
    captions = list(csv.DictReader((HERE / "captions.tsv").open(encoding="utf-8"), delimiter="\t"))
    session = list(csv.DictReader((HERE / "session.tsv").open(encoding="utf-8"), delimiter="\t"))
    assert len(captions) == len(session) == 58
    assert all(caption["text"] == row["spoken"] for caption, row in zip(captions, session))
    assert any(row["text"] == "箱子是空的。我引开他们。" for row in captions)
    assert any(row["text"] == "不对啊。" for row in captions)
    assert not any(row["text"] in ("空箱子，看我遛他们！", "嗯？不对啊。") for row in captions)
    assert all(float(first["end"]) <= float(second["start"]) for first, second in zip(captions, captions[1:]))

    roles = sorted({row["role"] for row in captions})
    files = [
        OUTPUTS / "mix.wav", OUTPUTS / "dialogue.wav", OUTPUTS / "music.flac",
        OUTPUTS / "effects.flac", OUTPUTS / "voice-space.flac",
        *[OUTPUTS / f"voice-{role}.flac" for role in roles],
    ]
    probes = {}
    for path in files:
        assert path.is_file(), path
        info = probe(path)
        assert info["sample_rate"] == RATE, (path, info)
        assert info["channels"] == 2, (path, info)
        assert info["duration_ts"] == EXPECTED_SAMPLES, (path, info)
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2", "-i", str(path), "-f", "null", "-"],
            check=True,
        )
        probes[path.name] = info

    old_audition = probe(OUTPUTS / "audition-old.wav")
    new_audition = probe(OUTPUTS / "audition-new.wav")
    assert old_audition == new_audition
    processed = sorted((RUNTIME / "processed").glob("v*.wav"))
    assert len(processed) == 58
    selected = json.loads((HERE / "logs/takes.json").read_text(encoding="utf-8"))
    final_ids = {item["selected_id"] for item in selected}
    assert {"f01", "f02", "f03", "y14", "b15"}.issubset(final_ids)
    for identifier in ("f01", "f02", "f03", "y14", "b15"):
        receipt = json.loads((RUNTIME / "raw" / f"{identifier}.json").read_text(encoding="utf-8"))
        assert receipt["model"] == "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"

    report = {
        "status": "pass",
        "caption_count": len(captions),
        "roles": roles,
        "exact_samples": EXPECTED_SAMPLES,
        "program_files": probes,
        "audition_duration_ts": old_audition["duration_ts"],
        "processed_cue_count": len(processed),
        "qwen_final_repair_ids": ["f01", "f02", "f03", "y14", "b15"],
        "decode_errors": 0,
    }
    (HERE / "logs/validation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

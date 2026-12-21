#!/usr/bin/env python3
"""Generate directed stock-voice Mandarin takes with Qwen3-TTS."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

sys.modules["kernels"] = None
from qwen_tts import Qwen3TTSModel  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("schedule")
    parser.add_argument("output")
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--seed", type=int, default=916031)
    parser.add_argument("--model", default="Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice")
    args = parser.parse_args()

    destination = Path(args.output)
    destination.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(args.schedule, encoding="utf-8"), delimiter="\t"))
    takes = [row for row in rows if not row["reuse"]]
    torch.set_num_threads(2)
    model = Qwen3TTSModel.from_pretrained(
        args.model,
        device_map="cuda:0",
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
    )
    for offset in range(0, len(takes), args.batch):
        batch = takes[offset : offset + args.batch]
        if all((destination / f"{row['id']}.json").exists() for row in batch):
            continue
        seed = args.seed + offset
        torch.manual_seed(seed)
        np.random.seed(seed)
        random.seed(seed)
        started = time.monotonic()
        audio, rate = model.generate_custom_voice(
            text=[row["spoken"] for row in batch],
            speaker=[row["speaker"] for row in batch],
            language=["Chinese"] * len(batch),
            instruct=[row["direction"] for row in batch],
            max_new_tokens=112,
            temperature=0.72,
            top_k=28,
            top_p=0.90,
            repetition_penalty=1.08,
        )
        elapsed = time.monotonic() - started
        for row, samples in zip(batch, audio):
            path = destination / f"{row['id']}.wav"
            sf.write(path, samples, rate, subtype="PCM_24")
            receipt = {
                **row,
                "model": "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
                "seed": seed,
                "sample_rate": rate,
                "frames": len(samples),
                "seconds": round(len(samples) / rate, 4),
                "batch_seconds": round(elapsed, 3),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            path.with_suffix(".json").write_text(
                json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(path.name, receipt["seconds"], flush=True)


if __name__ == "__main__":
    main()

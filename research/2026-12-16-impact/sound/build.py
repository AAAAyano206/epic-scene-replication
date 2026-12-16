#!/usr/bin/env python3
"""Build the frame-locked V8 soundtrack from the retained V7 stems.

Only the action windows listed in cues.tsv are replaced.  Dialogue, score and
all other production sound retain the V7 source performances.  At 48 kHz and
24 fps every picture frame maps to exactly 2,000 audio samples.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import os
import subprocess
import time
from pathlib import Path

os.environ.update(
    OPENBLAS_NUM_THREADS="1",
    OMP_NUM_THREADS="1",
    VECLIB_MAXIMUM_THREADS="1",
)

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
V7 = ROOT / "research/2026-12-16-rail/sound"
OUTPUTS = HERE / "outputs"
WORK = HERE / ".work"
LOGS = HERE / "logs"
RATE = 48_000
FPS = 24
SECONDS = 300
TOTAL_FRAMES = FPS * SECONDS

spec = importlib.util.spec_from_file_location("v7_sound_build", V7 / "build.py")
if spec is None or spec.loader is None:
    raise RuntimeError("cannot load the retained V7 sound builder")
v7 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v7)
fx = v7.fx

FFMPEG = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
    "-threads", "2", "-filter_threads", "1", "-filter_complex_threads", "1",
]

REQUIRED_CUES = {
    "train-approach", "train-crossing", "tunnel-scrape", "mirror-break",
    "side-squeeze", "roll-curb-contact", "roll-side-impact",
    "roll-roof-impact", "missed-exit",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_cues() -> dict[str, dict[str, object]]:
    with (HERE / "cues.tsv").open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source, delimiter="\t")
        expected = ["cue", "frame", "duration_frames", "gain_db", "pan_start", "pan_end", "picture_alignment"]
        if reader.fieldnames != expected:
            raise ValueError(f"cues.tsv header must be {expected}")
        cues: dict[str, dict[str, object]] = {}
        for number, row in enumerate(reader, 2):
            cue = row["cue"].strip()
            if not cue or cue in cues:
                raise ValueError(f"invalid or duplicate cue at row {number}")
            frame = int(row["frame"])
            duration = int(row["duration_frames"])
            if not 0 <= frame < TOTAL_FRAMES or not 1 <= duration <= TOTAL_FRAMES - frame:
                raise ValueError(f"cue outside picture at row {number}")
            cues[cue] = {
                "cue": cue,
                "frame": frame,
                "duration_frames": duration,
                "seconds": frame / FPS,
                "duration_seconds": duration / FPS,
                "gain_db": float(row["gain_db"]),
                "pan_start": float(row["pan_start"]),
                "pan_end": float(row["pan_end"]),
                "picture_alignment": row["picture_alignment"].strip(),
            }
    missing = REQUIRED_CUES - cues.keys()
    if missing:
        raise ValueError(f"missing cues: {sorted(missing)}")
    if cues["mirror-break"]["frame"] < cues["tunnel-scrape"]["frame"]:
        raise ValueError("mirror break precedes the initial scrape")
    if not (
        cues["roll-curb-contact"]["frame"]
        < cues["roll-side-impact"]["frame"]
        < cues["roll-roof-impact"]["frame"]
    ):
        raise ValueError("roll contact order must be curb, side, roof")
    return cues


def dialogue_edits(cues: dict[str, dict[str, object]]) -> list[dict[str, object]]:
    edits = [dict(item) for item in v7.DIALOGUE_EDITS]
    missed = float(cues["missed-exit"]["seconds"])
    for item in edits:
        if item["id"] == "missed-exit-after-picture":
            item["target_start"] = missed
    return edits


def render_dialogue_patch(source: Path, destination: Path,
                          edits: list[dict[str, object]]) -> None:
    split = len(edits) + 1
    labels = ["base", *[f"s{i}" for i in range(len(edits))]]
    graph = [f"[0:a]asplit={split}" + "".join(f"[{label}]" for label in labels)]
    expression = "+".join(f"between(t,{start:.3f},{end:.3f})" for start, end in v7.MUTES)
    graph.append(f"[base]volume=0:enable='{expression}'[main]")
    mix_labels = ["main"]
    for index, edit in enumerate(edits):
        delay_samples = round(float(edit["target_start"]) * RATE)
        graph.append(
            f"[s{index}]atrim=start={edit['source_start']:.3f}:end={edit['source_end']:.3f},"
            f"asetpts=PTS-STARTPTS,adelay=delays={delay_samples}S:all=1[o{index}]"
        )
        mix_labels.append(f"o{index}")
    graph.append(
        "".join(f"[{label}]" for label in mix_labels)
        + f"amix=inputs={len(mix_labels)}:normalize=0:dropout_transition=0,"
          "atrim=0:300,asetpts=N/SR/TB[out]"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [*FFMPEG, "-y", "-i", str(source), "-filter_complex", ";".join(graph),
         "-map", "[out]", "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s24le",
         str(destination)],
        check=True,
    )


def rail_rumble(rng: np.random.Generator, duration: float) -> np.ndarray:
    count = round(duration * RATE)
    t = np.arange(count, dtype=np.float32) / RATE
    noise = fx.shaped_noise(rng, duration, 5, 95)
    low = np.sin(2 * math.pi * (43 + 2.2 * np.sin(2 * math.pi * 0.35 * t)) * t)
    envelope = np.maximum(np.sin(np.linspace(0, math.pi, count, dtype=np.float32)), 0.0) ** 0.7
    return fx.fade(np.tanh((noise * 0.33 + low * 0.48) * envelope).astype(np.float32), 0.35, 0.60)


def roll_grind(rng: np.random.Generator, duration: float) -> np.ndarray:
    count = round(duration * RATE)
    t = np.arange(count, dtype=np.float32) / RATE
    gravel = fx.shaped_noise(rng, duration, 3, 38)
    body = np.sin(2 * math.pi * (82 + 9 * np.sin(2 * math.pi * 5.2 * t)) * t)
    pulses = 0.38 + 0.62 * np.maximum(0, np.sin(2 * math.pi * 10.8 * t))
    signal = np.tanh((gravel * 0.48 + body * 0.25) * pulses)
    return fx.fade(signal.astype(np.float32), 0.015, 0.28)


def render_sfx(cues: dict[str, dict[str, object]], destination: Path) -> dict[str, float]:
    rng = np.random.default_rng(26_121_608)
    temp = WORK / "sfx.f32"
    stage = fx.Stage(temp)

    def add(signal: np.ndarray, name: str, offset: float = 0.0,
            level_delta: float = 0.0) -> None:
        cue = cues[name]
        stage.add(
            signal,
            float(cue["seconds"]) + offset,
            float(cue["gain_db"]) + level_delta,
            float(cue["pan_start"]),
            float(cue["pan_end"]),
        )

    approach = cues["train-approach"]
    add(rail_rumble(rng, float(approach["duration_seconds"])), "train-approach")
    crossing = cues["train-crossing"]
    crossing_end = float(crossing["seconds"]) + float(crossing["duration_seconds"])
    when = float(crossing["seconds"])
    index = 0
    while when < crossing_end:
        add(
            fx.resample_pitch(fx.gear_clack(rng), 0.66 + 0.06 * (index % 3)),
            "train-crossing", when - float(crossing["seconds"]), -min(index * 0.28, 5.0),
        )
        when += 0.235
        index += 1

    scrape = cues["tunnel-scrape"]
    add(fx.scrape(rng, float(scrape["duration_seconds"])), "tunnel-scrape")
    add(fx.synth_impact(rng, 0.34, 0.37), "mirror-break")
    add(fx.gear_clack(rng), "mirror-break", 0.02, 1.0)
    add(fx.glass_burst(rng, 0.38), "mirror-break", 0.06, -6.0)

    squeeze = cues["side-squeeze"]
    add(fx.scrape(rng, float(squeeze["duration_seconds"])), "side-squeeze")
    add(fx.tire_squeal(rng, min(1.15, float(squeeze["duration_seconds"])), 0.46),
        "side-squeeze", 0.18, -7.0)

    add(fx.synth_impact(rng, 0.26, 0.30), "roll-curb-contact")
    add(fx.tire_squeal(rng, 0.46, 0.37), "roll-curb-contact", 0.0, -4.0)
    add(fx.synth_impact(rng, 0.62, 0.84), "roll-side-impact")
    add(fx.glass_burst(rng, 0.82), "roll-side-impact", 0.055, -2.8)
    add(fx.debris_tail(rng, 1.20), "roll-side-impact", 0.08, -7.0)
    add(fx.synth_impact(rng, 0.74, 1.02), "roll-roof-impact")
    add(roll_grind(rng, 2.35), "roll-roof-impact", 0.04, -3.0)
    add(fx.debris_tail(rng, 1.65), "roll-roof-impact", 0.06, -5.5)

    stats = fx.write_stage(stage, destination)
    stage.close()
    temp.unlink(missing_ok=True)
    return stats


def write_captions(edits: list[dict[str, object]]) -> int:
    with v7.SOURCES["captions"].open(newline="", encoding="utf-8-sig") as source:
        rows = list(csv.DictReader(source, delimiter="\t"))
    rebuilt: list[dict[str, object]] = []
    for row in rows:
        start = float(row["start"])
        text = row["text"]
        if text == "差一点儿……我没事。":
            continue
        if text == "我没事儿……快叫救护车！":
            rebuilt.append({"start": 212.940, "end": 213.700, "role": "蓝", "text": "我没事儿。"})
            continue
        if text in ("已经叫了……吓死我了。", "该死！错过出口了！") or 286.8 < start < 290:
            continue
        rebuilt.append({"start": start, "end": float(row["end"]), "role": row["role"], "text": text})
    for edit in edits:
        rebuilt.append({
            "start": float(edit["target_start"]),
            "end": float(edit["target_start"]) + float(edit["source_end"]) - float(edit["source_start"]),
            "role": edit["role"],
            "text": edit["text"],
        })
    rebuilt.sort(key=lambda row: float(row["start"]))
    for previous, current in zip(rebuilt, rebuilt[1:]):
        if float(previous["end"]) > float(current["start"]):
            raise RuntimeError(f"overlapping captions: {previous} / {current}")
    with (HERE / "captions.tsv").open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=["start", "end", "role", "text"], delimiter="\t", lineterminator="\n")
        writer.writeheader()
        for row in rebuilt:
            writer.writerow({
                **row,
                "start": f"{float(row['start']):.6f}".rstrip("0").rstrip("."),
                "end": f"{float(row['end']):.6f}".rstrip("0").rstrip("."),
            })

    def stamp(seconds: float) -> str:
        millis = round(seconds * 1000)
        return f"00:{millis // 60_000:02d}:{millis // 1000 % 60:02d},{millis % 1000:03d}"

    srt = "".join(
        f"{number}\n{stamp(float(row['start']))} --> {stamp(float(row['end']))}\n{row['text']}\n\n"
        for number, row in enumerate(rebuilt, 1)
    )
    (OUTPUTS / "captions.srt").write_text(srt, encoding="utf-8")
    return len(rebuilt)


def production_duck_expression(cues: dict[str, dict[str, object]]) -> str:
    factors = []
    for start_name, end_name, lead, tail in (
        ("tunnel-scrape", "mirror-break", 0.16, 0.65),
        ("side-squeeze", "side-squeeze", 0.16, 2.05),
        ("roll-curb-contact", "roll-roof-impact", 0.16, 2.60),
    ):
        start = float(cues[start_name]["seconds"])
        start = min(start, {"tunnel-scrape": 169.95, "side-squeeze": 193.8, "roll-curb-contact": 200.4}[start_name])
        end = float(cues[end_name]["seconds"]) + tail
        # Reach silence exactly on the contact frame, then restore the old
        # production bed gradually after the replacement event has decayed.
        factors.append(
            f"if(lt(t,{start - lead:.6f}),1,"
            f"if(lt(t,{start:.6f}),({start:.6f}-t)/{lead:.6f},"
            f"if(lt(t,{end:.6f}),0,"
            f"if(lt(t,{end + 0.16:.6f}),(t-{end:.6f})/0.16,1))))"
        )
    return "*".join(f"({factor})" for factor in factors)


def render_mix(dialogue: Path, room: Path, sfx: Path, destination: Path,
               cues: dict[str, dict[str, object]]) -> None:
    score_options = (
        fx.score_automation()
        + ",volume=-3.0dB,volume=-6dB:enable='between(t,0,12)+between(t,20,54)+between(t,139,161)+between(t,278,300)'"
    )
    duck = production_duck_expression(cues)
    graph = (
        f"[0:a]{score_options}[mus];"
        "[2:a]asplit=3[ds][dp][d];"
        "[mus][ds]sidechaincompress=threshold=0.009:ratio=7:attack=8:release=440[score];"
        f"[1:a]volume='{duck}':eval=frame[production];"
        "[production][4:a]amix=inputs=2:normalize=0:dropout_transition=0,volume=0.9dB,highpass=f=28[car];"
        "[car][dp]sidechaincompress=threshold=0.013:ratio=4:attack=6:release=280[prod];"
        "[d]volume=2.4dB[voice];"
        "[score][prod][voice][3:a]amix=inputs=4:normalize=0:dropout_transition=0,"
        "loudnorm=I=-16.6:LRA=13:TP=-1.5,"
        "alimiter=limit=0.855:attack=4:release=85:level=false:latency=true,"
        "atrim=0:300,afade=t=in:d=0.12,afade=t=out:st=299:d=1[mix]"
    )
    inputs = [v7.SOURCES["score"], v7.SOURCES["production"], dialogue, room, sfx]
    subprocess.run(
        [*FFMPEG, "-y", *[item for path in inputs for item in ("-i", str(path))],
         "-filter_complex", graph, "-map", "[mix]", "-ar", str(RATE), "-ac", "2",
         "-c:a", "pcm_s24le", str(destination)],
        check=True,
    )


def main() -> None:
    started = time.monotonic()
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    source_hashes = v7.verify_sources()
    cues = read_cues()
    edits = dialogue_edits(cues)
    dialogue = WORK / "dialogue-v8.wav"
    room = WORK / "room-v8.wav"
    sfx = WORK / "sfx-v8.wav"
    render_dialogue_patch(v7.SOURCES["dialogue"], dialogue, edits)
    render_dialogue_patch(v7.SOURCES["room"], room, edits)
    sfx_stats = render_sfx(cues, sfx)
    caption_count = write_captions(edits)
    render_mix(dialogue, room, sfx, OUTPUTS / "mix.wav", cues)
    log = {
        "baseline": "V7 retained dialogue, room, score and production stems",
        "seconds": SECONDS,
        "picture_fps": FPS,
        "sample_rate": RATE,
        "samples_per_frame": RATE // FPS,
        "source_sha256": source_hashes,
        "cue_sha256": sha256(HERE / "cues.tsv"),
        "cues": list(cues.values()),
        "production_duck_expression": production_duck_expression(cues),
        "caption_count": caption_count,
        "sfx_patch_stats": sfx_stats,
        "output_sha256": sha256(OUTPUTS / "mix.wav"),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "new_voice_generation": False,
    }
    (LOGS / "build.json").write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(log, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

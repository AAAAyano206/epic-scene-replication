#!/usr/bin/env python3
"""Render the restrained V9 dialogue stems and exact five-minute soundtrack."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import time
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNTIME = ROOT / ".runtime/structure9/sound"
RAW = RUNTIME / "raw"
PROCESSED = RUNTIME / "processed"
OUTPUTS = HERE / "outputs"
LOGS = HERE / "logs"
SESSION = HERE / "session.tsv"
RATE = 48_000
SECONDS = 300.0
FFMPEG = [
    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
    "-threads", "2", "-filter_threads", "1", "-filter_complex_threads", "1",
]

SOURCES = {
    "score": ROOT / ".runtime/redline-music/v2/redline-v2-score.wav",
    "production": ROOT / ".runtime/recast/production.wav",
    "sfx": ROOT / "research/2026-12-16-impact/sound/.work/sfx-v8.wav",
    "old_mix": ROOT / "research/2026-12-16-impact/sound/outputs/mix.wav",
}

RETAKES = {
    "v01": "f01",
    "v02": "f02",
    "v03": "f03",
    "v04": "r04",
    "v12": "r12",
    "v14": "y14",
    "v15": "b15",
    "v40": "r40",
    "v49": "r49",
    "v50": "r50",
}

PAN = {
    "父": (0.75, 0.75),
    "拍卖师": (0.78, 0.78),
    "红": (0.82, 0.72),
    "蓝": (0.72, 0.82),
    "黄": (0.76, 0.84),
    "灰": (0.84, 0.72),
    "记者": (0.76, 0.76),
}


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(result.stdout.strip())


def loudness(path: Path) -> dict[str, float]:
    result = subprocess.run(
        [
            *FFMPEG, "-loglevel", "info", "-i", str(path), "-af",
            "loudnorm=I=-16.5:LRA=13:TP=-1.5:print_format=json", "-f", "null", "-",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    match = re.search(r'\{\s*"input_i".*?\}', result.stderr, re.DOTALL)
    if not match:
        raise RuntimeError("loudnorm did not report measurements")
    values = json.loads(match.group())
    return {
        "integrated_lufs": float(values["input_i"]),
        "loudness_range_lu": float(values["input_lra"]),
        "true_peak_dbtp": float(values["input_tp"]),
    }


def score_automation() -> str:
    regions = (
        (0, 8.8, -3), (8.8, 9.25, -8), (9.25, 11.8, -30), (11.8, 14, -10),
        (14, 54, -7), (54, 96, -1), (96, 113, -3), (113, 135, -5),
        (126, 130, -8), (135, 166, -7.5), (166, 171.8, 0.5), (171.8, 173.8, -16),
        (173.8, 180, -4), (180, 198.9, -1), (198.9, 204.0, -20),
        (204, 210, -5), (210, 232, 0.5), (232, 240, -3.5), (240, 246, -6.0),
        (246, 251, -12), (251, 255, -5), (255, 270, -7), (270, 300, -10),
    )
    return ",".join(
        f"volume={gain}dB:enable='between(t,{start},{end})'" for start, end, gain in regions
    )


def production_duck_expression() -> str:
    cues = {}
    with (ROOT / "research/2026-12-16-impact/sound/cues.tsv").open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            cues[row["cue"]] = {
                **row,
                "seconds": float(row["frame"]) / 24.0,
                "duration_seconds": float(row["duration_frames"]) / 24.0,
            }
    factors = []
    for start_name, end_name, lead, tail in (
        ("tunnel-scrape", "mirror-break", 0.16, 0.65),
        ("side-squeeze", "side-squeeze", 0.16, 2.05),
        ("roll-curb-contact", "roll-roof-impact", 0.16, 2.60),
    ):
        start = float(cues[start_name]["seconds"])
        start = min(start, {"tunnel-scrape": 169.95, "side-squeeze": 193.8, "roll-curb-contact": 200.4}[start_name])
        end = float(cues[end_name]["seconds"]) + tail
        factors.append(
            f"if(lt(t,{start - lead:.6f}),1,"
            f"if(lt(t,{start:.6f}),({start:.6f}-t)/{lead:.6f},"
            f"if(lt(t,{end:.6f}),0,"
            f"if(lt(t,{end + 0.16:.6f}),(t-{end:.6f})/0.16,1))))"
        )
    return "*".join(f"({factor})" for factor in factors)


def render_cues(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    receipts = []
    for row in rows:
        source_id = row["reuse"] or row["id"]
        selected_id = RETAKES.get(source_id, source_id)
        source = RAW / f"{selected_id}.wav"
        if not source.is_file():
            raise FileNotFoundError(source)
        target_seconds = float(row["end"]) - float(row["start"])
        source_seconds = duration(source)
        speaking_target = max(0.20, target_seconds - 0.075)
        tempo = max(1.0, source_seconds / speaking_target)
        left, right = PAN[row["role"]]
        filters = ["aresample=48000"]
        if tempo > 1.005:
            filters.append(f"atempo={tempo:.8f}")
        filters.extend(
            [
                "highpass=f=95",
                "lowpass=f=10500",
                "acompressor=threshold=-24dB:ratio=2.2:attack=7:release=95:makeup=1.4dB",
                f"pan=stereo|c0={left}*c0|c1={right}*c0",
                "afade=t=in:d=0.012",
                f"afade=t=out:st={max(0.0, target_seconds - 0.045):.6f}:d=0.04",
                f"apad=pad_dur={target_seconds:.6f}",
                f"atrim=0:{target_seconds:.6f}",
            ]
        )
        destination = PROCESSED / f"{row['id']}.wav"
        run(
            [
                *FFMPEG, "-y", "-i", str(source), "-af", ",".join(filters),
                "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s24le", str(destination),
            ]
        )
        receipts.append(
            {
                **row,
                "source_id": source_id,
                "selected_id": selected_id,
                "source_seconds": round(source_seconds, 4),
                "window_seconds": round(target_seconds, 4),
                "tempo": round(tempo, 5),
                "processed_sha256": sha256(destination),
            }
        )
    return receipts


def mix_timeline(rows: list[dict[str, str]], destination: Path, *, wet: bool = False) -> None:
    inputs = [PROCESSED / f"{row['id']}.wav" for row in rows]
    filters = []
    labels = []
    for index, row in enumerate(rows):
        delay = round(float(row["start"]) * 1000)
        label = f"a{index}"
        if wet:
            # A quiet delayed copy supplies early reflections without old-version speech.
            scene_delay = 43 if row["role"] in ("拍卖师", "记者") else 24
            if row["role"] == "父":
                scene_delay = 31
            filters.append(
                f"[{index}:a]adelay={scene_delay}|{scene_delay + 7},highpass=f=240,"
                f"lowpass=f=5200,volume=-17dB,adelay={delay}|{delay}[{label}]"
            )
        else:
            filters.append(f"[{index}:a]adelay={delay}|{delay}[{label}]")
        labels.append(f"[{label}]")
    filters.append(
        f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:dropout_transition=0,"
        f"apad,atrim=0:{SECONDS}[mix]"
    )
    run(
        [
            *FFMPEG, "-y", *[item for path in inputs for item in ("-i", str(path))],
            "-filter_complex", ";".join(filters), "-map", "[mix]", "-ar", str(RATE), "-ac", "2",
            "-c:a", "flac" if destination.suffix == ".flac" else "pcm_s24le", str(destination),
        ]
    )


def render_stems(rows: list[dict[str, str]]) -> tuple[Path, Path]:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    by_role: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_role[row["role"]].append(row)
    for role, role_rows in by_role.items():
        mix_timeline(role_rows, OUTPUTS / f"voice-{role}.flac")
    dialogue = OUTPUTS / "dialogue.wav"
    space = OUTPUTS / "voice-space.flac"
    mix_timeline(rows, dialogue)
    mix_timeline(rows, space, wet=True)
    return dialogue, space


def render_program_stems(dialogue: Path, space: Path) -> tuple[Path, Path]:
    music = OUTPUTS / "music.flac"
    effects = OUTPUTS / "effects.flac"
    music_filters = score_automation() + ",volume=-3.0dB,volume=-6dB:enable='between(t,0,12)+between(t,20,54)+between(t,139,161)+between(t,278,300)',atrim=0:300"
    run([*FFMPEG, "-y", "-i", str(SOURCES["score"]), "-af", music_filters, "-ar", str(RATE), "-ac", "2", "-c:a", "flac", str(music)])
    duck = production_duck_expression()
    graph = (
        f"[0:a]volume='{duck}':eval=frame[production];"
        "[production][1:a]amix=inputs=2:normalize=0:dropout_transition=0,"
        "volume=0.9dB,highpass=f=28,apad,atrim=0:300[effects]"
    )
    run(
        [
            *FFMPEG, "-y", "-i", str(SOURCES["production"]), "-i", str(SOURCES["sfx"]),
            "-filter_complex", graph, "-map", "[effects]", "-ar", str(RATE), "-ac", "2",
            "-c:a", "flac", str(effects),
        ]
    )
    return music, effects


def render_mix(dialogue: Path, space: Path, music: Path, effects: Path) -> Path:
    destination = OUTPUTS / "mix.wav"
    graph = (
        "[0:a]asplit=2[ds][d];"
        "[2:a][ds]sidechaincompress=threshold=0.009:ratio=7:attack=8:release=440[score];"
        "[3:a][d]sidechaincompress=threshold=0.013:ratio=4:attack=6:release=280[effects];"
        "[0:a][1:a]amix=inputs=2:normalize=0:dropout_transition=0,volume=2.0dB[voice];"
        "[score][effects][voice]amix=inputs=3:normalize=0:dropout_transition=0,"
        "loudnorm=I=-16.6:LRA=13:TP=-1.5,"
        "alimiter=limit=0.855:attack=4:release=85:level=false:latency=true,"
        "atrim=0:300,afade=t=in:d=0.12,afade=t=out:st=299:d=1[mix]"
    )
    run(
        [
            *FFMPEG, "-y", "-i", str(dialogue), "-i", str(space), "-i", str(music), "-i", str(effects),
            "-filter_complex", graph, "-map", "[mix]", "-ar", str(RATE), "-ac", "2",
            "-c:a", "pcm_s24le", str(destination),
        ]
    )
    return destination


def render_audition(source: Path, destination: Path) -> None:
    segments = ((0.45, 9.2), (30.5, 53.5), (89.4, 107.0), (278.0, 300.0))
    filters = []
    labels = []
    for index, (start, end) in enumerate(segments):
        filters.append(f"[0:a]atrim={start}:{end},asetpts=PTS-STARTPTS,afade=t=in:d=0.03,afade=t=out:st={end-start-0.05}:d=0.05[s{index}]")
        labels.append(f"[s{index}]")
    filters.append(f"{''.join(labels)}concat=n={len(labels)}:v=0:a=1[a]")
    run(
        [
            *FFMPEG, "-y", "-i", str(source), "-filter_complex", ";".join(filters), "-map", "[a]",
            "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s24le", str(destination),
        ]
    )


def render_cpu_failure(destination: Path) -> None:
    sources = [RUNTIME / "cpu-retakes" / f"{identifier}.wav" for identifier in ("f01", "f02", "f03", "y14", "b15")]
    if not all(path.is_file() for path in sources):
        return
    labels = "".join(f"[{index}:a]" for index in range(len(sources)))
    run(
        [
            *FFMPEG, "-y", *[item for path in sources for item in ("-i", str(path))],
            "-filter_complex", f"{labels}concat=n={len(sources)}:v=0:a=1[a]", "-map", "[a]",
            "-ar", str(RATE), "-ac", "1", "-c:a", "flac", str(destination),
        ]
    )


def write_captions(rows: list[dict[str, str]]) -> Path:
    destination = HERE / "captions.tsv"
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["start", "end", "role", "text"], delimiter="\t", lineterminator="\n"
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {"start": row["start"], "end": row["end"], "role": row["role"], "text": row["spoken"]}
            )
    return destination


def main() -> None:
    started = time.monotonic()
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    for source in SOURCES.values():
        if not source.is_file():
            raise FileNotFoundError(source)
    rows = list(csv.DictReader(SESSION.open(encoding="utf-8"), delimiter="\t"))
    captions = write_captions(rows)
    receipts = render_cues(rows)
    dialogue, space = render_stems(rows)
    music, effects = render_program_stems(dialogue, space)
    mix = render_mix(dialogue, space, music, effects)
    render_audition(SOURCES["old_mix"], OUTPUTS / "audition-old.wav")
    render_audition(mix, OUTPUTS / "audition-new.wav")
    cpu_failure = OUTPUTS / "audition-cpu-failed.flac"
    render_cpu_failure(cpu_failure)

    files = [dialogue, space, music, effects, mix, OUTPUTS / "audition-old.wav", OUTPUTS / "audition-new.wav"]
    if cpu_failure.is_file():
        files.append(cpu_failure)
    files.extend(sorted(OUTPUTS.glob("voice-*.flac")))
    report = {
        "sample_rate": RATE,
        "channels": 2,
        "mix_seconds": duration(mix),
        "cue_count": len(rows),
        "generated_take_count": len({item["selected_id"] for item in receipts}),
        "archival_reuse_count": sum(bool(row["reuse"]) for row in rows),
        "retakes_selected": RETAKES,
        "voice_models": {
            "primary": "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
            "final_repair_model": "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
            "final_repair_ids": ["f01", "f02", "f03", "y14", "b15"],
            "rejected_cpu_model": "hexgrad/Kokoro-82M-v1.1-zh sherpa-onnx int8",
            "rejected_cpu_sample": cpu_failure.name if cpu_failure.is_file() else None,
        },
        "tempo": {
            "median": sorted(float(item["tempo"]) for item in receipts)[len(receipts) // 2],
            "over_1_10": sum(float(item["tempo"]) > 1.10 for item in receipts),
            "maximum": max(float(item["tempo"]) for item in receipts),
        },
        "loudness": loudness(mix),
        "source_sha256": {name: sha256(path) for name, path in SOURCES.items()},
        "captions_sha256": sha256(captions),
        "outputs": {path.name: {"seconds": duration(path), "sha256": sha256(path)} for path in files},
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    if abs(report["mix_seconds"] - SECONDS) > 0.001:
        raise RuntimeError(f"unexpected mix duration: {report['mix_seconds']}")
    (LOGS / "takes.json").write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (LOGS / "build.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

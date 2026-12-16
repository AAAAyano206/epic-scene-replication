#!/usr/bin/env python3
"""Build a timed dialogue-and-score readthrough for the continuity board.

The input is ``shots.json`` in this directory.  Dialogue is extracted only from
role-prefixed Chinese corner quotes in each shot's ``sound`` field.  The script
uses the already-downloaded Kokoro model and local music stems, then produces a
300-second AAC readthrough, subtitles, and a machine-readable placement report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RUNTIME = ROOT / ".runtime/continuity-voice"
OUTPUTS = HERE / "outputs"
SHOTS = HERE / "shots.json"
MODEL = ROOT / ".runtime/redline-voice/neural/models/kokoro-int8-multi-lang-v1_1"
GENERATOR = ROOT / "research/2026-12-15-redline/voice/generate-kokoro.py"
VOICE_PYTHON = ROOT / ".runtime/redline-voice/neural/venv/bin/python"
SOURCE_CAST = ROOT / "research/2026-12-15-redline/voice/kokoro-cast.json"
SCORE = ROOT / ".runtime/redline-music/v2/redline-v2-score.wav"
LOW = ROOT / ".runtime/redline-music/redline-low.wav"
FILM_SECONDS = 300.0
SAMPLE_RATE = 48_000
LINE_RE = re.compile(r"(红|蓝|黄|灰|父|记者)「([^」]+)」")
MAX_TEMPO = 1.10

ROLE_KEYS = {"红": "red", "蓝": "blue", "黄": "yellow", "灰": "grey", "父": "dad"}
REPORTER_VOICE = {"sid": 18, "speaker": "zf_024", "speed": 1.00}


def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
    """Run a checked command without inheriting stdin."""
    return subprocess.run(
        command,
        check=True,
        stdin=subprocess.DEVNULL,
        text=True,
        **kwargs,
    )


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            value.update(block)
    return value.hexdigest()


def media_seconds(path: Path) -> float:
    result = run(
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
        capture_output=True,
    )
    return float(result.stdout.strip())


def measure_loudness(path: Path) -> dict[str, float]:
    result = run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-af",
            "loudnorm=I=-16:LRA=11:TP=-1.5:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
    )
    matches = re.findall(r'\{\s*"input_i".*?\}', result.stderr, re.DOTALL)
    if not matches:
        raise RuntimeError("FFmpeg did not return a loudness measurement")
    measured = json.loads(matches[-1])
    return {
        "integrated_lufs": float(measured["input_i"]),
        "true_peak_dbtp": float(measured["input_tp"]),
        "loudness_range_lu": float(measured["input_lra"]),
        "threshold_lufs": float(measured["input_thresh"]),
    }


def load_shots(path: Path) -> list[dict[str, object]]:
    shots = json.loads(path.read_text())
    if not isinstance(shots, list) or not shots:
        raise ValueError("shots.json must be a non-empty JSON array")
    expected = list(range(1, len(shots) + 1))
    actual = [shot.get("n") for shot in shots]
    if actual != expected:
        raise ValueError(f"shot numbers must be consecutive from 1, got {actual}")
    prior_end = 0.0
    for shot in shots:
        start = float(shot["start"])
        end = float(shot["end"])
        if abs(start - prior_end) > 0.001 or end <= start:
            raise ValueError(f"invalid timing at shot {shot['n']}: {start}–{end}")
        if not isinstance(shot.get("sound", ""), str):
            raise ValueError(f"shot {shot['n']} sound must be a string")
        prior_end = end
    if abs(float(shots[0]["start"])) > 0.001:
        raise ValueError("the first shot must start at 0.000 seconds")
    if abs(prior_end - FILM_SECONDS) > 0.001:
        raise ValueError(f"the final shot must end at {FILM_SECONDS:.3f} seconds")
    return shots


def dialogue_manifest(shots: list[dict[str, object]]) -> list[dict[str, object]]:
    source_cast = json.loads(SOURCE_CAST.read_text())["roles"]
    cast = {role: source_cast[key] for role, key in ROLE_KEYS.items()}
    cast["记者"] = REPORTER_VOICE
    entries: list[dict[str, object]] = []
    for shot in shots:
        for local_index, match in enumerate(LINE_RE.finditer(str(shot["sound"])), 1):
            role, text = match.groups()
            voice = cast[role]
            entries.append(
                {
                    "id": f"s{int(shot['n']):03d}l{local_index:02d}",
                    "shot": int(shot["n"]),
                    "role": role,
                    "text": text.strip(),
                    "sid": voice["sid"],
                    "speaker": voice["speaker"],
                    "speed": voice["speed"],
                }
            )
    if not entries:
        raise ValueError("shots.json contains no role-prefixed corner-quoted dialogue")
    return entries


def ensure_dialogue(
    entries: list[dict[str, object]],
) -> tuple[dict[str, dict[str, object]], Path]:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    expected = json.dumps(entries, ensure_ascii=False, indent=2) + "\n"
    version = hashlib.sha256(expected.encode()).hexdigest()[:16]
    cache = RUNTIME / version
    lines = cache / "lines"
    manifest = cache / "manifest.json"
    cache.mkdir(parents=True, exist_ok=True)
    if manifest.exists() and manifest.read_text() != expected:
        raise ValueError(f"hash collision in voice cache {cache}")
    manifest.write_text(expected)
    receipt = lines / "receipt.json"
    if not receipt.exists():
        required = [VOICE_PYTHON, GENERATOR, MODEL, SOURCE_CAST]
        absent = [str(path) for path in required if not path.exists()]
        if absent:
            raise FileNotFoundError("missing local voice dependencies: " + ", ".join(absent))
        run([str(VOICE_PYTHON), str(GENERATOR), str(manifest), str(MODEL), str(lines)])
    data = json.loads(receipt.read_text())
    takes = {str(take["id"]): take for take in data["takes"]}
    wanted = {str(entry["id"]) for entry in entries}
    if set(takes) != wanted:
        raise ValueError("voice receipt does not match the current dialogue manifest")
    return takes, manifest


def trim_dialogue(
    takes: dict[str, dict[str, object]], manifest: Path
) -> dict[str, dict[str, object]]:
    """Remove head and tail digital silence while retaining breath room."""
    trimmed_dir = manifest.parent / "trimmed-v2"
    trimmed_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, dict[str, object]] = {}
    for name, take in takes.items():
        source = ROOT / str(take["wav"])
        target = trimmed_dir / f"{name}.wav"
        if not target.exists():
            run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-nostdin",
                    "-y",
                    "-i",
                    str(source),
                    "-af",
                    (
                        "silenceremove=start_periods=1:start_duration=0.015:"
                        "start_threshold=-55dB:start_silence=0.06,areverse,"
                        "silenceremove=start_periods=1:start_duration=0.015:"
                        "start_threshold=-55dB:start_silence=0.08,areverse"
                    ),
                    "-ar",
                    str(SAMPLE_RATE),
                    "-ac",
                    "1",
                    "-c:a",
                    "pcm_s24le",
                    str(target),
                ]
            )
        duration = media_seconds(target)
        if duration <= 0.15:
            raise ValueError(f"silence trimming removed line {name}")
        result[name] = {
            **take,
            "source_wav": str(source.relative_to(ROOT)),
            "wav": str(target.relative_to(ROOT)),
            "trimmed_duration_seconds": round(duration, 3),
            "trimmed_sha256": digest(target),
        }
    return result


def place_dialogue(
    shots: list[dict[str, object]],
    entries: list[dict[str, object]],
    takes: dict[str, dict[str, object]],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    by_shot: dict[int, list[dict[str, object]]] = {}
    for entry in entries:
        take = takes[str(entry["id"])]
        path = ROOT / str(take["wav"])
        duration = media_seconds(path)
        by_shot.setdefault(int(entry["shot"]), []).append(
            {**entry, "wav": path, "duration": duration, "sha256": digest(path)}
        )

    placements: list[dict[str, object]] = []
    overflows: list[dict[str, object]] = []
    for shot in shots:
        lines = by_shot.get(int(shot["n"]), [])
        if not lines:
            continue
        start = float(shot["start"])
        end = float(shot["end"])
        gap = 0.26
        usable = end - start - 0.64
        speech_seconds = sum(float(line["duration"]) for line in lines)
        available_speech = usable - gap * (len(lines) - 1)
        requested_tempo = speech_seconds / available_speech if available_speech > 0 else 99.0
        tempo = min(MAX_TEMPO, max(1.0, requested_tempo))
        required = speech_seconds / tempo + gap * (len(lines) - 1)
        if required > usable + 0.001:
            overflows.append(
                {
                    "shot": int(shot["n"]),
                    "available_seconds": round(max(0.0, usable), 3),
                    "required_seconds": round(required, 3),
                    "over_by_seconds": round(required - usable, 3),
                    "tempo_already_applied": round(tempo, 5),
                    "dialogue": [line["text"] for line in lines],
                }
            )
        cursor = start + max(0.32, (end - start - required) * 0.46)
        for line in lines:
            source_duration = float(line["duration"])
            line_duration = source_duration / tempo
            line_end = cursor + line_duration
            placements.append(
                {
                    **line,
                    "source_duration": round(source_duration, 3),
                    "duration": round(line_duration, 3),
                    "tempo": round(tempo, 5),
                    "start": round(cursor, 3),
                    "end": round(line_end, 3),
                    "shot_start": start,
                    "shot_end": end,
                }
            )
            cursor = line_end + gap
    return placements, overflows


def srt_time(seconds: float) -> str:
    milliseconds = round(seconds * 1000)
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    secs, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"


def write_subtitles(placements: list[dict[str, object]], target: Path) -> None:
    blocks = []
    for number, line in enumerate(placements, 1):
        blocks.append(
            f"{number}\n{srt_time(float(line['start']))} --> "
            f"{srt_time(float(line['end']))}\n{line['role']}：{line['text']}\n"
        )
    target.write_text("\n".join(blocks) + "\n")


def audio_filter(role: str, start: float) -> str:
    base = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono"
    if role == "灰":
        return base + ",highpass=f=170,lowpass=f=4300,acompressor=threshold=-20dB:ratio=2.2"
    if role == "父":
        if start >= 260.0:
            return base + ",highpass=f=160,lowpass=f=4800,aecho=0.72:0.20:52:0.12"
        return base + ",highpass=f=260,lowpass=f=3150,acompressor=threshold=-22dB:ratio=2.8"
    return base + ",highpass=f=90,acompressor=threshold=-18dB:ratio=1.8"


def music_dip_expression() -> str:
    """Lower the score smoothly around playback, impact, and final memory."""
    windows = [
        (134.6, 135.0, 151.0, 151.5, 0.08),
        (197.6, 198.0, 209.0, 209.5, 0.16),
        (279.6, 280.0, 284.0, 284.6, 0.14),
    ]
    expression = "1"
    for fade_in, low_start, low_end, fade_out, level in reversed(windows):
        down = f"1+({level}-1)*(t-{fade_in})/({low_start}-{fade_in})"
        up = f"{level}+(1-{level})*(t-{low_end})/({fade_out}-{low_end})"
        expression = (
            f"if(between(t,{fade_in},{low_start}),{down},"
            f"if(between(t,{low_start},{low_end}),{level},"
            f"if(between(t,{low_end},{fade_out}),{up},{expression})))"
        )
    return expression


def build_mix(placements: list[dict[str, object]], target: Path) -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    required = [SCORE, LOW]
    absent = [str(path) for path in required if not path.exists()]
    if absent:
        raise FileNotFoundError("missing local music stems: " + ", ".join(absent))
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
    command += ["-i", str(SCORE), "-i", str(LOW)]
    for line in placements:
        command += ["-i", str(line["wav"])]

    dip = music_dip_expression()
    filters = [
        f"[0:a]atrim=0:{FILM_SECONDS},volume=-21dB,volume='{dip}':eval=frame,asetpts=PTS-STARTPTS[score]",
        f"[1:a]atrim=0:{FILM_SECONDS},volume=-28dB,volume='{dip}':eval=frame,asetpts=PTS-STARTPTS[low]",
    ]
    dialogue_labels = []
    for index, line in enumerate(placements, 2):
        delay = round(float(line["start"]) * 1000)
        label = f"d{index}"
        filters.append(
            f"[{index}:a]{audio_filter(str(line['role']), float(line['start']))},"
            f"atempo={float(line['tempo']):.5f},"
            f"adelay={delay}:all=1[{label}]"
        )
        dialogue_labels.append(f"[{label}]")
    filters.append(
        "".join(dialogue_labels)
        + f"amix=inputs={len(dialogue_labels)}:normalize=0:dropout_transition=0,"
        f"apad=whole_dur={FILM_SECONDS}[dialogue]"
    )
    filters.append(
        f"[score][low]amix=inputs=2:normalize=0[bed];"
        f"[bed][dialogue]sidechaincompress=threshold=0.018:ratio=8:attack=35:release=420[ducked];"
        f"[ducked][dialogue]amix=inputs=2:normalize=0:weights='1 1',"
        f"alimiter=limit=0.70:attack=5:release=80,"
        f"loudnorm=I=-16:LRA=11:TP=-1.5,atrim=0:{FILM_SECONDS},"
        "aformat=sample_rates=48000:channel_layouts=stereo[out]"
    )
    command += [
        "-filter_complex",
        ";\n".join(filters),
        "-map",
        "[out]",
        "-t",
        str(FILM_SECONDS),
        "-c:a",
        "aac",
        "-b:a",
        "256k",
        "-movflags",
        "+faststart",
        str(target),
    ]
    run(command)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shots", type=Path, default=SHOTS)
    args = parser.parse_args()
    shots = load_shots(args.shots)
    entries = dialogue_manifest(shots)
    takes, manifest = ensure_dialogue(entries)
    takes = trim_dialogue(takes, manifest)
    placements, overflows = place_dialogue(shots, entries, takes)

    OUTPUTS.mkdir(parents=True, exist_ok=True)
    report_path = HERE / "readthrough.json"
    report: dict[str, object] = {
        "status": "dialogue_too_long" if overflows else "ready_to_mix",
        "duration_seconds": FILM_SECONDS,
        "sample_rate": SAMPLE_RATE,
        "dialogue_count": len(placements),
        "shots_with_dialogue": len({line["shot"] for line in placements}),
        "overflows": overflows,
        "placements": [
            {key: value for key, value in line.items() if key != "wav"}
            for line in placements
        ],
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    if overflows:
        for issue in overflows:
            print(
                f"shot {issue['shot']} dialogue is {issue['over_by_seconds']:.3f}s too long",
                file=sys.stderr,
            )
        raise SystemExit(2)

    subtitle = OUTPUTS / "readthrough.srt"
    audio = OUTPUTS / "readthrough.m4a"
    write_subtitles(placements, subtitle)
    build_mix(placements, audio)
    duration = media_seconds(audio)
    if abs(duration - FILM_SECONDS) > 0.02:
        raise RuntimeError(f"readthrough duration is {duration:.3f}, expected {FILM_SECONDS:.3f}")
    report.update(
        {
            "status": "complete",
            "output": str(audio.relative_to(ROOT)),
            "output_seconds": round(duration, 3),
            "output_sha256": digest(audio),
            "loudness": measure_loudness(audio),
            "subtitles": str(subtitle.relative_to(ROOT)),
            "subtitles_sha256": digest(subtitle),
            "music": [str(SCORE.relative_to(ROOT)), str(LOW.relative_to(ROOT))],
            "voice_manifest": str(manifest.relative_to(ROOT)),
            "threads": 1,
        }
    )
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"wrote {audio} ({duration:.3f}s), {len(placements)} dialogue lines")


if __name__ == "__main__":
    main()

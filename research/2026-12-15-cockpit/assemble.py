#!/usr/bin/env python3
"""Replace approved cockpit shots while preserving all other encoded packets.

The previous master was assembled from independently encoded shots, so every
editorial boundary is a keyframe.  This script uses FFmpeg's segment muxer to
split those packets without decoding.  Only rows changed in ``approved.json``
are rendered again with the V2 finishing pipeline.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess as sp
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
V2 = HERE.parent / "2026-12-15-crossing"
FFMPEG = [
    "ffmpeg",
    "-hide_banner",
    "-loglevel",
    "error",
    "-nostdin",
    "-threads",
    "2",
    "-filter_threads",
    "1",
]


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def probe(path: Path) -> dict:
    data = json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,"
                "sample_rate,channels,duration:format=duration",
                "-of",
                "json",
                path,
            ]
        )
    )
    video = next(stream for stream in data["streams"] if stream["codec_type"] == "video")
    audio = next((stream for stream in data["streams"] if stream["codec_type"] == "audio"), None)
    return {
        "size": [video["width"], video["height"]],
        "frames": int(video["nb_frames"]),
        "fps": video["r_frame_rate"],
        "video_codec": video["codec_name"],
        "seconds": float(data["format"]["duration"]),
        "audio_codec": audio["codec_name"] if audio else None,
        "audio_seconds": float(audio["duration"]) if audio else None,
        "sample_rate": int(audio["sample_rate"]) if audio else None,
        "channels": int(audio["channels"]) if audio else None,
        "sha256": sha256(path),
        "bytes": path.stat().st_size,
    }


def audio_packet_hash(path: Path) -> str:
    text = sp.check_output(
        [
            *FFMPEG,
            "-i",
            path,
            "-map",
            "0:a:0",
            "-c",
            "copy",
            "-f",
            "hash",
            "-hash",
            "sha256",
            "-",
        ],
        text=True,
    ).strip()
    return text.removeprefix("SHA256=")


def load_rows(path: Path) -> list[dict]:
    rows = json.loads(path.read_text())
    if not isinstance(rows, list):
        raise ValueError(f"expected a shot list in {path}")
    return rows


def validate(original: list[dict], approved: list[dict]) -> list[int]:
    if len(original) != 102 or len(approved) != len(original):
        raise ValueError("approved.json must contain the complete 102-shot edit")
    changed: list[int] = []
    clock = 0
    for index, (before, after) in enumerate(zip(original, approved), start=1):
        for field in ("at", "frames"):
            if after.get(field) != before.get(field):
                raise ValueError(f"shot {index}: {field} may not change")
        if after["at"] != clock or after["frames"] <= 0:
            raise ValueError(f"shot {index}: non-contiguous or empty edit")
        clock += after["frames"]
        for field in ("take", "kind", "source", "first", "top", "left", "width", "grade", "flip", "board"):
            if field not in after:
                raise ValueError(f"shot {index}: missing {field}")
        source = ROOT / after["source"]
        if not source.is_file():
            raise FileNotFoundError(source)
        if after != before:
            changed.append(index)
    if clock != 7200:
        raise ValueError(f"approved edit has {clock} frames, expected 7200")
    return changed


def load_finisher(runtime: Path):
    spec = importlib.util.spec_from_file_location("cockpit_v2_finish", V2 / "finish.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load V2 finishing pipeline")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.tmp = runtime
    module.cache = runtime / "conform"
    module.cache.mkdir(parents=True, exist_ok=True)
    return module


def split_master(master: Path, original: list[dict], split_dir: Path) -> list[Path]:
    split_dir.mkdir(parents=True, exist_ok=True)
    parts = [split_dir / f"{index:03d}.mp4" for index in range(1, len(original) + 1)]
    stamp = split_dir / "master.sha256"
    signature = sha256(master)
    valid = stamp.exists() and stamp.read_text().strip() == signature and all(path.is_file() for path in parts)
    if valid:
        valid = all(probe(path)["frames"] == row["frames"] for path, row in zip(parts, original))
    if not valid:
        times = ",".join(f"{row['at'] / 24:.6f}" for row in original[1:])
        for path in parts:
            path.unlink(missing_ok=True)
        sp.run(
            [
                *FFMPEG,
                "-y",
                "-i",
                master,
                "-map",
                "0:v:0",
                "-an",
                "-c",
                "copy",
                "-f",
                "segment",
                "-segment_times",
                times,
                "-reset_timestamps",
                "1",
                split_dir / "%03d.mp4",
            ],
            check=True,
        )
        generated = sorted(split_dir.glob("[0-9][0-9][0-9].mp4"))
        # The segment muxer numbers from zero.  Rename only after a complete split.
        if len(generated) != len(parts):
            raise RuntimeError(f"master split produced {len(generated)} parts")
        staging = []
        for index, path in enumerate(generated, start=1):
            target = split_dir / f"shot-{index:03d}.mp4"
            path.replace(target)
            staging.append(target)
        for target, path in zip(staging, parts):
            target.replace(path)
    counts = [probe(path)["frames"] for path in parts]
    expected = [row["frames"] for row in original]
    if counts != expected:
        mismatch = next((i + 1, got, want) for i, (got, want) in enumerate(zip(counts, expected)) if got != want)
        raise RuntimeError(f"packet split is not frame-exact at shot {mismatch[0]}: {mismatch[1]} != {mismatch[2]}")
    stamp.write_text(signature+"\n")
    return parts


def render_changes(approved: list[dict], changed: list[int], runtime: Path) -> dict[int, Path]:
    finisher = load_finisher(runtime)
    rendered: dict[int, Path] = {}
    for number in changed:
        row = approved[number - 1]
        path = finisher.render(row)
        if path is None or finisher.film.nframes(path) != row["frames"]:
            raise RuntimeError(f"shot {number} did not render frame-exactly")
        rendered[number] = Path(path)
    return rendered


def assemble(args: argparse.Namespace) -> dict:
    case_dir = args.case_dir.resolve()
    approved_path = (args.approved or case_dir / "approved.json").resolve()
    if approved_path == HERE/'approved.json' and not args.validate_only:
        from check import approved as verified
        if load_rows(approved_path) != verified():
            raise ValueError('The reviewed frame ranges changed')
    master = args.source_master.resolve()
    output_dir = args.output_dir.resolve()
    runtime = args.runtime.resolve()
    original = load_rows(V2 / "edit.json")
    approved = load_rows(approved_path)
    changed = validate(original, approved)
    if args.validate_only:
        result = {"shots": len(approved), "frames": sum(row["frames"] for row in approved), "changed_shots": changed}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result

    output_dir.mkdir(parents=True, exist_ok=True)
    (case_dir / "logs").mkdir(parents=True, exist_ok=True)
    segments = split_master(master, original, runtime / "source-packets")
    replacements = render_changes(approved, changed, runtime)
    selected = [replacements.get(index, segment) for index, segment in enumerate(segments, start=1)]
    manifest = runtime / "tideline-iii.ffconcat"
    manifest.write_text("ffconcat version 1.0\n" + "".join(f"file '{path.resolve()}'\n" for path in selected))

    film = output_dir / "tideline-iii.mp4"
    sp.run(
        [
            *FFMPEG,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            manifest,
            "-i",
            master,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            "-metadata",
            "title=潮汐线    TIDELINE    III",
            film,
        ],
        check=True,
    )
    info = probe(film)
    if info["size"] != [1920, 900] or info["frames"] != 7200 or info["fps"] != "24/1":
        raise RuntimeError(f"invalid master video: {info}")
    if abs(info["seconds"] - 300) > 0.002 or info["audio_seconds"] is None or abs(info["audio_seconds"] - 300) > 0.025:
        raise RuntimeError(f"invalid master duration: {info}")
    source_audio = audio_packet_hash(master)
    output_audio = audio_packet_hash(film)
    if source_audio != output_audio:
        raise RuntimeError("audio packets changed during the visual repair")

    screen = output_dir / "tideline-iii-screen.mp4"
    sp.run(
        [
            *FFMPEG,
            "-y",
            "-i",
            film,
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-vf",
            "scale=1280:600:flags=lanczos,setsar=1",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-crf",
            "18",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            screen,
        ],
        check=True,
    )
    screen_info = probe(screen)
    if screen_info["size"] != [1280, 600] or screen_info["frames"] != 7200:
        raise RuntimeError(f"invalid viewing copy: {screen_info}")
    if audio_packet_hash(screen) != source_audio:
        raise RuntimeError("viewing-copy audio packets changed")

    subtitles = V2 / "outputs" / "tideline-ii.srt"
    if subtitles.is_file():
        shutil.copyfile(subtitles, output_dir / "tideline-iii.srt")
    report = {
        "source_master": str(master.relative_to(ROOT)),
        "source_sha256": sha256(master),
        "approved_sha256": sha256(approved_path),
        "shots": len(approved),
        "changed_shots": changed,
        "stream_copied_shots": len(approved) - len(changed),
        "audio_packet_sha256": source_audio,
        "master": info,
        "screen": screen_info,
    }
    log = case_dir / "logs" / "assemble.json"
    log.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case-dir", type=Path, default=HERE)
    parser.add_argument("--approved", type=Path)
    parser.add_argument("--source-master", type=Path, default=V2 / "outputs" / "tideline-ii.mp4")
    parser.add_argument("--output-dir", type=Path, default=HERE / "outputs")
    parser.add_argument("--runtime", type=Path, default=ROOT / ".runtime" / "cockpit" / "assembly")
    parser.add_argument("--validate-only", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    assemble(parse_args())

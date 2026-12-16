#!/usr/bin/env python3
"""Finish the 300-second SECOND TRACK edit without temporal interpolation.

``edit.json`` is the editorial contract.  Each output frame is assigned to the
nearest source-frame centre inside the row's ``count`` range.  A source frame
may therefore be repeated or skipped for a speed change, but two source frames
are never blended and no synthetic in-between frame is created.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess as sp
import time
from pathlib import Path
from typing import NamedTuple

os.environ.update(
    OMP_NUM_THREADS="1",
    OPENBLAS_NUM_THREADS="1",
    VECLIB_MAXIMUM_THREADS="1",
)

import numpy as np
from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUTS = HERE / "outputs"
LOGS = HERE / "logs"
RUNTIME = ROOT / ".runtime" / "blackbox"
WIDTH, HEIGHT, FPS, TOTAL_FRAMES = 1920, 900, 24, 7200
FRAME_BYTES = WIDTH * HEIGHT * 3
FONT = Path("/System/Library/Fonts/Hiragino Sans GB.ttc")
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
COLOR_TAGS = [
    "-color_primaries",
    "bt709",
    "-colorspace",
    "bt709",
    "-color_trc",
    "bt709",
]


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def file_record(path: Path) -> dict:
    return {"path": str(path.relative_to(ROOT)), "sha256": sha256(path), "bytes": path.stat().st_size}


def video_probe(path: Path) -> dict:
    data = json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,sample_rate,channels,duration:format=duration",
                "-of",
                "json",
                path,
            ]
        )
    )
    video = next((item for item in data["streams"] if item["codec_type"] == "video"), None)
    audio = next((item for item in data["streams"] if item["codec_type"] == "audio"), None)
    return {
        "size": [video["width"], video["height"]] if video else None,
        "frames": int(video["nb_frames"]) if video and video.get("nb_frames") not in (None, "N/A") else None,
        "fps": video["r_frame_rate"] if video else None,
        "video_codec": video["codec_name"] if video else None,
        "seconds": float(data["format"]["duration"]),
        "audio_codec": audio["codec_name"] if audio else None,
        "audio_seconds": float(audio["duration"]) if audio and audio.get("duration") not in (None, "N/A") else None,
        "sample_rate": int(audio["sample_rate"]) if audio else None,
        "channels": int(audio["channels"]) if audio else None,
        "sha256": sha256(path),
        "bytes": path.stat().st_size,
    }


def source_probe(path: Path) -> dict:
    data = json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=codec_name,width,height,r_frame_rate,nb_frames,duration",
                "-of",
                "json",
                path,
            ]
        )
    )["streams"][0]
    if data["r_frame_rate"] != "24/1" or data.get("nb_frames") in (None, "N/A"):
        raise ValueError(f"source must be constant 24 fps with a frame count: {path}")
    return {
        "codec": data["codec_name"],
        "size": [data["width"], data["height"]],
        "fps": data["r_frame_rate"],
        "frames": int(data["nb_frames"]),
        "sha256": sha256(path),
        "bytes": path.stat().st_size,
    }


def grade_filter(number: int) -> str:
    if number in (33, 72):
        return "eq=contrast=1.035:saturation=0.56:brightness=0.008,colorbalance=rm=0.032:bm=-0.032:rh=0.031:bh=-0.045:pl=0,noise=c0s=6:c0f=t+u:c0_seed=451"
    if number in (26, 27, 28, 39, 87, 88, 90):
        return "curves=all=0/0 0.25/0.18 0.5/0.33 0.8/0.53 1/0.75,eq=contrast=1.025:saturation=0.79,colorbalance=rs=-0.016:bs=0.013:rm=-0.046:bm=0.052:rh=-0.03:bh=0.075"
    if number == 30:
        return "eq=saturation=0.84:brightness=-0.041,colorbalance=rs=-0.015:bs=0.035:bm=0.018:pl=0"
    if number in (31, 32, 34, 35, 36, 37, 38, 76, 89, 96):
        return "eq=contrast=1.004:saturation=0.825:brightness=0.006,colorbalance=rs=-0.012:bs=0.028:rm=-0.012:bm=0.009:pl=0"
    if number in (77, 79, 80, 81, 83, 95) or 54 <= number <= 70:
        return "eq=contrast=1.014:saturation=0.845:brightness=-0.014,colorbalance=rs=-0.022:gs=0.003:bs=0.035:rm=0.01:bh=-0.029:pl=0"
    if 40 <= number <= 53:
        return "eq=contrast=1.005:saturation=0.884:brightness=-0.026,colorbalance=rs=-0.023:bs=0.024:rm=0.009:rh=0.021:bh=-0.024:pl=0"
    return "eq=contrast=1.006:saturation=0.845:brightness=0.002,colorbalance=rs=-0.007:gs=0.007:bm=-0.010:rh=0.018:bh=-0.015:pl=0"


class Dialogue(NamedTuple):
    start: float
    end: float
    role: str
    text: str
    first_frame: int
    end_frame: int


def load_dialogue(path: Path) -> list[Dialogue]:
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != ["start", "end", "role", "text"]:
            raise ValueError("dialogue.tsv header must be start, end, role, text")
        rows = []
        for line, item in enumerate(reader, start=2):
            start, end = float(item["start"]), float(item["end"])
            if not 0 <= start < end <= 300 or not item["role"].strip() or not item["text"].strip():
                raise ValueError(f"invalid dialogue.tsv row {line}")
            rows.append(
                Dialogue(
                    start=start,
                    end=end,
                    role=item["role"].strip(),
                    text=item["text"].strip(),
                    first_frame=round(start * FPS),
                    end_frame=round(end * FPS),
                )
            )
    for before, after in zip(rows, rows[1:]):
        if after.first_frame < before.end_frame:
            raise ValueError(f"overlapping dialogue at {after.start:.3f}s")
    return rows


def load_edit(path: Path) -> list[dict]:
    rows = json.loads(path.read_text())
    if not isinstance(rows, list) or not rows:
        raise ValueError("edit.json must be a non-empty array")
    required = {"source", "first", "count", "at", "frames", "width", "top", "left", "grade", "flip"}
    clock = 0
    for index, row in enumerate(rows, start=1):
        missing = required - row.keys()
        if missing:
            raise ValueError(f"shot {index} missing {sorted(missing)}")
        if row["at"] != clock or not all(isinstance(row[key], int) for key in ("first", "count", "at", "frames", "width", "top", "left", "grade")):
            raise ValueError(f"shot {index} has invalid frame fields")
        if row["first"] < 0 or row["count"] <= 0 or row["frames"] <= 0 or row["width"] <= 0:
            raise ValueError(f"shot {index} has an empty or negative range")
        if not isinstance(row["flip"], bool):
            raise ValueError(f"shot {index} flip must be boolean")
        height = row.get("height", row["width"] * 15 // 32)
        if not isinstance(height, int) or height <= 0:
            raise ValueError(f"shot {index} has invalid height")
        source_name = Path(row["source"])
        if source_name.is_absolute():
            raise ValueError(f"shot {index} source must be relative to the repository")
        source = (ROOT / source_name).resolve()
        if not source.is_relative_to(ROOT) or not source.is_file():
            raise FileNotFoundError(source)
        clock += row["frames"]
    if clock != TOTAL_FRAMES:
        raise ValueError(f"edit covers {clock} frames, expected {TOTAL_FRAMES}")
    return rows


def nearest_indices(count: int, frames: int) -> list[int]:
    # Map each destination-frame centre to the source-frame cell containing it.
    # This is nearest-neighbour temporal resampling, including fractional ratios.
    return [min(count - 1, ((2 * output + 1) * count) // (2 * frames)) for output in range(frames)]


def subtitle_layer(text: str) -> tuple[int, int, np.ndarray]:
    font_size = 42
    while True:
        font = ImageFont.truetype(str(FONT), font_size, index=2)
        probe = Image.new("L", (1, 1))
        box = ImageDraw.Draw(probe).textbbox((0, 0), text, font=font, stroke_width=2)
        if box[2] - box[0] <= 1540 or font_size <= 32:
            break
        font_size -= 2
    width = box[2] - box[0] + 32
    height = box[3] - box[1] + 24
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.text(
        (width // 2, height // 2 - 1),
        text,
        font=font,
        fill=(245, 245, 242, 255),
        stroke_width=2,
        stroke_fill=(8, 10, 12, 220),
        anchor="mm",
    )
    x = (WIDTH - width) // 2
    y = 824 - height // 2
    return x, y, np.asarray(layer)


def alpha_over(frame: np.ndarray, overlay: np.ndarray, x: int = 0, y: int = 0) -> None:
    height, width = overlay.shape[:2]
    if x < 0 or y < 0 or x + width > WIDTH or y + height > HEIGHT:
        raise ValueError("overlay is outside the 1920x900 canvas")
    alpha = overlay[:, :, 3:4].astype(np.uint16)
    if not np.any(alpha):
        return
    source = overlay[:, :, :3].astype(np.uint16)
    target = frame[y : y + height, x : x + width].astype(np.uint16)
    frame[y : y + height, x : x + width] = ((source * alpha + target * (255 - alpha) + 127) // 255).astype(np.uint8)


def gfx_inventory(directory: Path) -> dict[int, Path]:
    if not directory.exists():
        return {}
    result = {}
    for path in sorted(directory.glob("*.png")):
        if not re.fullmatch(r"\d{4}\.png", path.name):
            raise ValueError(f"graphics filename must be an absolute frame number: {path.name}")
        frame = int(path.stem)
        if not 0 <= frame < TOTAL_FRAMES:
            raise ValueError(f"graphics frame is outside the film: {path.name}")
        with Image.open(path) as image:
            if image.size != (WIDTH, HEIGHT) or image.mode != "RGBA":
                raise ValueError(f"graphics must be 1920x900 RGBA: {path}")
        result[frame] = path
    return result


def read_exact(stream, size: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < size:
        block = stream.read(size - len(chunks))
        if not block:
            break
        chunks.extend(block)
    return bytes(chunks)


def render_shot(
    number: int,
    row: dict,
    source_info: dict,
    dialogue: list[Dialogue],
    subtitle_masks: dict[str, tuple[int, int, np.ndarray]],
    graphics: dict[int, Path],
    cache: Path,
) -> tuple[Path, dict]:
    source = (ROOT / row["source"]).resolve()
    height = row.get("height", row["width"] * 15 // 32)
    if row["left"] < 0 or row["top"] < 0 or row["left"] + row["width"] > source_info["size"][0] or row["top"] + height > source_info["size"][1]:
        raise ValueError(f"shot {number} crop is outside {source_info['size']}")
    if row["first"] + row["count"] > source_info["frames"]:
        raise ValueError(f"shot {number} reads past source frame {source_info['frames']}")
    end = row["at"] + row["frames"]
    active_dialogue = [item for item in dialogue if item.end_frame > row["at"] and item.first_frame < end]
    active_gfx = {frame: path for frame, path in graphics.items() if row["at"] <= frame < end}
    dependencies = {
        "row": row,
        "source_sha256": source_info["sha256"],
        "dialogue": [(item.first_frame, item.end_frame, item.text) for item in active_dialogue],
        "gfx": {str(frame): sha256(path) for frame, path in active_gfx.items()},
        "script_sha256": sha256(Path(__file__)),
        "temporal_mapping": "floor((2*out+1)*count/(2*frames))",
    }
    key = hashlib.sha256(json.dumps(dependencies, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:18]
    destination = cache / f"{number:03d}-{row['at']:04d}-{key}.mp4"
    if destination.is_file() and video_probe(destination)["frames"] == row["frames"]:
        mapping = nearest_indices(row["count"], row["frames"])
        return destination, {
            "shot": number,
            "cache": "hit",
            "file": destination.name,
            "mapping_sha256": hashlib.sha256(np.asarray(mapping, dtype="<u4").tobytes()).hexdigest(),
            "unique_source_frames": len(set(mapping)),
            "repeated_output_frames": len(mapping) - len(set(mapping)),
            "unused_input_frames": row["count"] - len(set(mapping)),
        }

    mapping = nearest_indices(row["count"], row["frames"])
    crop = f"crop={row['width']}:{height}:{row['left']}:{row['top']}"
    filters = [crop]
    if row["flip"]:
        filters.append("hflip")
    filters.extend(
        [
            grade_filter(row["grade"]),
            "scale=1920:900:flags=lanczos+accurate_rnd:out_color_matrix=bt709",
            "setsar=1",
            "unsharp=5:5:0.16:3:3:0",
            "noise=c0s=2:c0f=t+u:c0_seed=619",
            "format=rgb24",
        ]
    )
    decoder = sp.Popen(
        [
            *FFMPEG,
            "-ss",
            f"{row['first'] / FPS:.9f}",
            "-i",
            source,
            "-an",
            "-frames:v",
            str(row["count"]),
            "-vf",
            ",".join(filters),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        stdout=sp.PIPE,
    )
    partial = destination.with_suffix(".tmp.mp4")
    partial.unlink(missing_ok=True)
    encoder = sp.Popen(
        [
            *FFMPEG,
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{WIDTH}x{HEIGHT}",
            "-r",
            str(FPS),
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-preset",
            "veryfast",
            "-crf",
            "14",
            "-pix_fmt",
            "yuv420p",
            *COLOR_TAGS,
            "-map_metadata",
            "-1",
            partial,
        ],
        stdin=sp.PIPE,
    )
    assert decoder.stdout is not None and encoder.stdin is not None
    current_index = -1
    current = b""
    read_frames = 0
    try:
        for output_index, source_index in enumerate(mapping):
            while current_index < source_index:
                current = read_exact(decoder.stdout, FRAME_BYTES)
                if len(current) != FRAME_BYTES:
                    raise RuntimeError(f"shot {number} decoder ended at source frame {current_index + 1}")
                current_index += 1
                read_frames += 1
            absolute = row["at"] + output_index
            if absolute<10 or absolute>=TOTAL_FRAMES-24:
                factor=min(1.,(absolute+1)/10,(TOTAL_FRAMES-1-absolute)/23)
                current=np.frombuffer(current,dtype=np.uint8)
                current=(np.arange(256)*factor).astype(np.uint8)[current].tobytes()
            has_dialogue = next((item for item in active_dialogue if item.first_frame <= absolute < item.end_frame), None)
            has_gfx = absolute in active_gfx
            if has_dialogue or has_gfx:
                frame = np.frombuffer(current, dtype=np.uint8).reshape(HEIGHT, WIDTH, 3).copy()
                if has_gfx:
                    with Image.open(active_gfx[absolute]) as image:
                        alpha_over(frame, np.asarray(image.convert("RGBA")))
                if has_dialogue:
                    x, y, layer = subtitle_masks[has_dialogue.text]
                    alpha_over(frame, layer, x, y)
                encoder.stdin.write(frame.tobytes())
            else:
                encoder.stdin.write(current)
        while read_frames < row["count"]:
            extra = read_exact(decoder.stdout, FRAME_BYTES)
            if len(extra) != FRAME_BYTES:
                raise RuntimeError(f"shot {number} decoder returned {read_frames} of {row['count']} frames")
            read_frames += 1
    finally:
        decoder.stdout.close()
        encoder.stdin.close()
        decode_status = decoder.wait()
        encode_status = encoder.wait()
    if decode_status != 0 or encode_status != 0:
        partial.unlink(missing_ok=True)
        raise RuntimeError(f"shot {number} failed, decoder={decode_status}, encoder={encode_status}")
    result = video_probe(partial)
    if result["size"] != [WIDTH, HEIGHT] or result["frames"] != row["frames"] or result["fps"] != "24/1":
        partial.unlink(missing_ok=True)
        raise RuntimeError(f"shot {number} output is invalid: {result}")
    partial.replace(destination)
    return destination, {
        "shot": number,
        "cache": "rendered",
        "file": destination.name,
        "mapping_sha256": hashlib.sha256(np.asarray(mapping, dtype="<u4").tobytes()).hexdigest(),
        "unique_source_frames": len(set(mapping)),
        "repeated_output_frames": len(mapping) - len(set(mapping)),
        "unused_input_frames": row["count"] - len(set(mapping)),
    }


def mux_video(parts: list[Path], audio: Path, target: Path, runtime: Path, start: float = 0, seconds: float = 300) -> None:
    manifest = runtime / (target.stem + ".ffconcat")
    manifest.write_text("ffconcat version 1.0\n" + "".join(f"file '{part.resolve()}'\n" for part in parts))
    partial = target.with_suffix(".tmp.mp4")
    partial.unlink(missing_ok=True)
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
            "-ss",
            f"{start:.9f}",
            "-t",
            f"{seconds:.9f}",
            "-i",
            audio,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            "-metadata",
            "title=第二轨    SECOND TRACK",
            partial,
        ],
        check=True,
    )
    partial.replace(target)


def verify(path: Path, frames: int, seconds: float, size: tuple[int, int], decode: bool = True) -> dict:
    data = video_probe(path)
    if data["size"] != list(size) or data["frames"] != frames or data["fps"] != "24/1":
        raise RuntimeError(f"invalid video stream: {data}")
    if abs(data["seconds"] - seconds) > 0.002 or data["audio_seconds"] is None or abs(data["audio_seconds"] - seconds) > 0.025:
        raise RuntimeError(f"invalid duration: {data}")
    if data["audio_codec"] != "aac" or data["sample_rate"] != 48000 or data["channels"] != 2:
        raise RuntimeError(f"invalid audio stream: {data}")
    if decode:
        sp.run([*FFMPEG, "-xerror", "-i", path, "-map", "0", "-f", "null", "-"], check=True)
    return data


def build(args: argparse.Namespace) -> None:
    started = time.monotonic()
    edit_path = (args.edit or HERE / "edit.json").resolve()
    dialogue_path = (args.dialogue or HERE / "dialogue.tsv").resolve()
    audio = (args.audio or OUTPUTS / "mix.wav").resolve()
    graphics_dir = (args.gfx or HERE / "gfx").resolve()
    runtime = args.runtime.resolve()
    cache = runtime / "shots"
    cache.mkdir(parents=True, exist_ok=True)
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    if not audio.is_file():
        raise FileNotFoundError(audio)
    rows = load_edit(edit_path)
    dialogue = load_dialogue(dialogue_path)
    graphics = gfx_inventory(graphics_dir)
    subtitle_masks = {item.text: subtitle_layer(item.text) for item in dialogue}
    source_records = {}
    for row in rows:
        name = row["source"]
        if name not in source_records:
            source_records[name] = source_probe((ROOT / name).resolve())

    selection = range(len(rows))
    if args.partial is not None:
        if not 1 <= args.partial <= len(rows):
            raise ValueError(f"partial shot must be from 1 to {len(rows)}")
        selection = [args.partial - 1]
    rendered = []
    shot_reports = []
    for index in selection:
        path, report = render_shot(
            index + 1,
            rows[index],
            source_records[rows[index]["source"]],
            dialogue,
            subtitle_masks,
            graphics,
            cache,
        )
        rendered.append(path)
        shot_reports.append(report)
        print(f"{index + 1:03d}/{len(rows):03d} {report['cache']} {path.name}", flush=True)

    if args.partial is not None:
        row = rows[args.partial - 1]
        target = OUTPUTS / f"partial-{args.partial:03d}.mp4"
        mux_video(rendered, audio, target, runtime, row["at"] / FPS, row["frames"] / FPS)
        result = verify(target, row["frames"], row["frames"] / FPS, (WIDTH, HEIGHT))
        report = {
            "mode": "partial",
            "shot": args.partial,
            "edit_sha256": sha256(edit_path),
            "dialogue_sha256": sha256(dialogue_path),
            "audio": file_record(audio),
            "shot_report": shot_reports[0],
            "output": result,
            "elapsed_seconds": round(time.monotonic() - started, 3),
        }
        (LOGS / f"partial-{args.partial:03d}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    master = OUTPUTS / "second-track.mp4"
    mux_video(rendered, audio, master, runtime)
    # The viewing-copy transcode below is also a full xerror decode of the
    # master, so an additional null decode would only spend time twice.
    master_result = verify(master, TOTAL_FRAMES, 300, (WIDTH, HEIGHT), decode=False)
    screen = OUTPUTS / "second-track-screen.mp4"
    partial_screen = screen.with_suffix(".tmp.mp4")
    partial_screen.unlink(missing_ok=True)
    sp.run(
        [
            *FFMPEG,
            "-y",
            "-xerror",
            "-i",
            master,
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
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            *COLOR_TAGS,
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            partial_screen,
        ],
        check=True,
    )
    partial_screen.replace(screen)
    screen_result = verify(screen, TOTAL_FRAMES, 300, (1280, 600))
    report = {
        "mode": "full",
        "edit": file_record(edit_path),
        "dialogue": file_record(dialogue_path),
        "audio": file_record(audio),
        "graphics": {str(frame): file_record(path) for frame, path in graphics.items()},
        "sources": {name: info for name, info in source_records.items()},
        "shots": shot_reports,
        "temporal_method": "centre-aligned nearest-neighbour source-frame selection; no temporal blend or synthetic interpolation",
        "master": master_result,
        "screen": screen_result,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (LOGS / "finish.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"master": master_result, "screen": screen_result, "elapsed_seconds": report["elapsed_seconds"]}, ensure_ascii=False, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edit", type=Path)
    parser.add_argument("--dialogue", type=Path)
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--gfx", type=Path)
    parser.add_argument("--runtime", type=Path, default=RUNTIME)
    parser.add_argument("--partial", type=int, help="render and mux one 1-based shot number")
    return parser.parse_args()


if __name__ == "__main__":
    build(parse_args())

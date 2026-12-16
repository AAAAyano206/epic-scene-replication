#!/usr/bin/env python3
"""Build a silent old/new cockpit comparison and a normal-sound pickup reel."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess as sp
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
V2 = HERE.parent / "2026-12-15-crossing"
SHOT_NUMBERS = [54, 56, 84, 86, 35, 75]
# Keep complete dialogue and the edit between driver and exterior in the sound reel.
CONTEXT = [(96,103), (147,159), (206,214), (234,249)]
FONT = Path("/System/Library/Fonts/Hiragino Sans GB.ttc")
FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "2", "-filter_threads", "1"]


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def frames(path: Path) -> int:
    return int(
        sp.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", path],
            text=True,
        )
    )


def duration(path: Path) -> float:
    return float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], text=True))


def label_image(text: str, path: Path, accent: tuple[int, int, int]) -> None:
    image = Image.new("RGBA", (960, 54), (12, 16, 20, 220))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 8, 53), fill=(*accent, 255))
    font = ImageFont.truetype(str(FONT), 28)
    draw.text((26, 27), text, font=font, fill=(255, 255, 255, 255), anchor="lm")
    image.save(path)


def compare_clip(old: Path, new: Path, row: dict, target: Path) -> None:
    start = row["at"] / 24
    length = row["frames"] / 24
    old_label = target.with_name(target.stem + "-old.png")
    new_label = target.with_name(target.stem + "-new.png")
    label_image("第二版", old_label, (168, 184, 194))
    label_image("驾驶位修正版", new_label, (245, 183, 73))
    filters = (
        "[0:v]setpts=PTS-STARTPTS,"
        "scale=960:450:flags=lanczos[old0];[old0][2:v]overlay=0:0:shortest=1[old];"
        "[1:v]setpts=PTS-STARTPTS,"
        "scale=960:450:flags=lanczos[new0];[new0][3:v]overlay=0:0:shortest=1[new];"
        "[old][new]vstack=inputs=2,setsar=1[v]"
    )
    sp.run(
        [
            *FFMPEG,
            "-y",
            "-ss",
            f"{start:.6f}",
            "-t",
            f"{length:.6f}",
            "-i",
            old,
            "-ss",
            f"{start:.6f}",
            "-t",
            f"{length:.6f}",
            "-i",
            new,
            "-loop",
            "1",
            "-i",
            old_label,
            "-loop",
            "1",
            "-i",
            new_label,
            "-filter_complex_threads", "2",
            "-filter_complex",
            filters,
            "-map",
            "[v]",
            "-frames:v",
            str(row["frames"]),
            "-an",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-crf",
            "16",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            target,
        ],
        check=True,
    )


def concat_copy(parts: list[Path], target: Path, manifest: Path) -> None:
    manifest.write_text("ffconcat version 1.0\n" + "".join(f"file '{part.resolve()}'\n" for part in parts))
    sp.run([*FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", manifest, "-map", "0:v:0", "-an", "-c", "copy", "-movflags", "+faststart", target], check=True)


def preview(master: Path, rows: list[dict], target: Path) -> None:
    chains: list[str] = []
    joins: list[str] = []
    inputs: list[object] = []
    for index, row in enumerate(rows):
        start = row["at"] / 24
        length = row["frames"] / 24
        inputs.extend(["-threads","1","-ss", f"{start:.6f}", "-t", f"{length:.6f}", "-i", master])
        chains.append(f"[{index}:v]setpts=PTS-STARTPTS[v{index}]")
        chains.append(f"[{index}:a]asetpts=PTS-STARTPTS,afade=t=in:d=0.040,afade=t=out:st={length-.060}:d=0.060[a{index}]")
        joins.append(f"[v{index}][a{index}]")
    filters = ";".join(chains + ["".join(joins) + f"concat=n={len(rows)}:v=1:a=1[v][a]"])
    total = sum(row["frames"] for row in rows)
    sp.run(
        [
            *FFMPEG,
            "-y",
            *inputs,
            "-filter_complex_threads", "2",
            "-filter_complex",
            filters,
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-frames:v",
            str(total),
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-crf",
            "16",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            target,
        ],
        check=True,
    )


def build(args: argparse.Namespace) -> None:
    case_dir = args.case_dir.resolve()
    output_dir = args.output_dir.resolve()
    runtime = args.runtime.resolve()
    old = args.old_master.resolve()
    new = args.new_master.resolve()
    approved = json.loads((args.approved or case_dir / "approved.json").read_text())
    if len(approved) != 102:
        raise ValueError("approved.json must contain all 102 shots")
    rows = [approved[number - 1] for number in SHOT_NUMBERS]
    if any(row["at"] + row["frames"] > 7200 for row in rows):
        raise ValueError("selected shot is outside the feature")
    output_dir.mkdir(parents=True, exist_ok=True)
    runtime.mkdir(parents=True, exist_ok=True)

    compare_parts = []
    for number, row in zip(SHOT_NUMBERS, rows):
        part = runtime / f"compare-{number:03d}.mp4"
        compare_clip(old, new, row, part)
        if frames(part) != row["frames"]:
            raise RuntimeError(f"comparison shot {number} has the wrong frame count")
        compare_parts.append(part)
    compare = output_dir / "compare.mp4"
    concat_copy(compare_parts, compare, runtime / "compare.ffconcat")

    reel = output_dir / "preview.mp4"
    segments=[dict(at=a*24,frames=(b-a)*24) for a,b in CONTEXT]
    preview(new, segments, reel)
    expected = sum(row["frames"] for row in rows)
    if frames(compare) != expected or frames(reel) != sum(s["frames"] for s in segments):
        raise RuntimeError("review reels are not frame-exact")
    report = {
        "shot_numbers": SHOT_NUMBERS,
        "frames": expected,
        "seconds": expected / 24,
        "compare": {"path": str(compare.relative_to(ROOT)), "sha256": sha256(compare), "seconds": duration(compare), "audio": False},
        "preview": {"ranges_seconds": CONTEXT, "frames": frames(reel), "path": str(reel.relative_to(ROOT)), "sha256": sha256(reel), "seconds": duration(reel), "audio": True},
    }
    log = case_dir / "logs" / "playback.json"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case-dir", type=Path, default=HERE)
    parser.add_argument("--approved", type=Path)
    parser.add_argument("--old-master", type=Path, default=V2 / "outputs" / "tideline-ii.mp4")
    parser.add_argument("--new-master", type=Path, default=HERE / "outputs" / "tideline-iii.mp4")
    parser.add_argument("--output-dir", type=Path, default=HERE / "outputs")
    parser.add_argument("--runtime", type=Path, default=ROOT / ".runtime" / "cockpit" / "playback")
    return parser.parse_args()


if __name__ == "__main__":
    build(parse_args())

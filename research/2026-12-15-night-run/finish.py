#!/usr/bin/env python3
"""Finish the 96 Hz PPM master and encode the three delivery videos.

The frame selection is intentionally discrete. No optical flow, interpolation, or
frame repetition is used. Grain is seeded by the source-frame index so the same
instant has the same finish in every delivery.
"""

from __future__ import annotations

import argparse
import ctypes as C
import hashlib
import json
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Sequence

import cv2
import numpy as np


MASTER_FPS = 96
FILM_SECONDS = 60
TURN_START = 48
TURN_SECONDS = 8
BASE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class FinishSettings:
    bloom_threshold: float = 0.76
    bloom_strength: float = 0.0
    streak_strength: float = 0.0
    vignette_strength: float = 0.105
    grain_sigma: float = 0.0039
    grain_seed: int = 261215


SETTINGS = FinishSettings()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def post_process(frame_bgr: np.ndarray, source_index: int, settings=SETTINGS) -> np.ndarray:
    """Apply restrained optical bloom, vignette, and deterministic fine grain."""
    if frame_bgr.dtype != np.uint8 or frame_bgr.ndim != 3 or frame_bgr.shape[2] != 3:
        raise ValueError("expected an 8-bit BGR image")
    dylib=BASE.parents[1]/'.runtime/night-run/grain.dylib'
    if dylib.is_file():
        result=np.ascontiguousarray(frame_bgr.copy())
        grain=C.CDLL(str(dylib)).grain
        grain.argtypes=[C.c_void_p,C.c_int,C.c_int,C.c_uint32,C.c_float,C.c_float]
        grain.restype=None
        grain(result.ctypes.data,result.shape[1],result.shape[0],settings.grain_seed+int(source_index)*104729,settings.vignette_strength,settings.grain_sigma)
        return result
    image = frame_bgr.astype(np.float32) / 255.0
    height, width = image.shape[:2]

    # Work from luminance so saturated lamps bloom without tinting the whole scene.
    luminance = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    mask = np.clip(
        (luminance - settings.bloom_threshold) / (1.0 - settings.bloom_threshold),
        0.0,
        1.0,
    )
    highlights = image * (mask * mask)[..., None]
    sigma = max(1.0, width / 310.0)
    bloom = cv2.GaussianBlur(highlights, (0, 0), sigmaX=sigma, sigmaY=sigma)
    # Anamorphic flare is kept faint and only comes from already bright pixels.
    streak = cv2.GaussianBlur(
        highlights,
        (0, 0),
        sigmaX=max(4.0, width / 54.0),
        sigmaY=max(0.55, height / 1150.0),
    )
    image += settings.bloom_strength * bloom + settings.streak_strength * streak

    yy, xx = np.mgrid[-1.0:1.0:complex(height), -1.0:1.0:complex(width)]
    radius = np.sqrt((xx * 0.82) ** 2 + yy**2)
    vignette = 1.0 - settings.vignette_strength * np.clip((radius - 0.33) / 0.92, 0, 1) ** 2
    image *= vignette[..., None]

    rng = np.random.default_rng(settings.grain_seed + int(source_index) * 104729)
    mono = rng.normal(0.0, settings.grain_sigma, (height, width, 1)).astype(np.float32)
    chroma = rng.normal(0.0, settings.grain_sigma * 0.16, image.shape).astype(np.float32)
    # Film grain is most visible in the middle values and recedes in clipped lamps.
    grain_weight = (0.40 + 0.60 * (1.0 - np.abs(luminance * 2.0 - 1.0)))[..., None]
    image += (mono + chroma) * grain_weight
    return np.clip(image * 255.0 + 0.5, 0, 255).astype(np.uint8)


def frame_path(frames_dir: Path, source_index: int) -> Path:
    return frames_dir / f"{source_index:05d}.ppm"


def validate_sources(frames_dir: Path, indices: Sequence[int]) -> tuple[int, int]:
    missing = [str(frame_path(frames_dir, index)) for index in indices if not frame_path(frames_dir, index).is_file()]
    if missing:
        sample = "\n".join(missing[:8])
        raise FileNotFoundError(f"missing {len(missing)} source frames, first entries:\n{sample}")
    first = cv2.imread(str(frame_path(frames_dir, indices[0])), cv2.IMREAD_COLOR)
    if first is None:
        raise ValueError(f"could not decode {frame_path(frames_dir, indices[0])}")
    height, width = first.shape[:2]
    if width % 2 or height % 2:
        raise ValueError(f"H.264 4:2:0 requires even dimensions, got {width}x{height}")
    return width, height


def encode_video(
    frames_dir: Path,
    indices: Sequence[int],
    output: Path,
    fps: int,
    audio: Path | None,
    audio_filter: str | None = None,
    audio_seek: float | None = None,
    ffmpeg: str = "ffmpeg",
) -> dict:
    width, height = validate_sources(frames_dir, indices)
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pixel_format",
        "bgr24",
        "-video_size",
        f"{width}x{height}",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
    ]
    if audio is not None:
        if not audio.is_file():
            raise FileNotFoundError(audio)
        if audio_seek is not None:
            command.extend(["-ss", f"{audio_seek:.6f}"])
        command.extend(["-i", str(audio)])
    command.extend(
        [
            "-map",
            "0:v:0",
            "-c:v",
            "h264_videotoolbox",
            "-profile:v","high",
            "-q:v","79",
            "-threads", "2",
            "-vf", "scale=out_color_matrix=bt709:flags=bicubic,format=yuv420p",
            "-metadata","title=回潮 / NIGHT RUN",
            "-metadata","comment=Original animation. Ferrari 458 model by vicent091036 via Three.js (CC BY 4.0), modified body, wheels and materials. Additional vehicles by Tevy (CC0). Environment textures by Poly Haven (CC0).",

            "-pix_fmt",
            "yuv420p",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-movflags",
            "+faststart",
        ]
    )
    if audio is not None:
        command.extend(["-map", "1:a:0", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2"])
        if audio_filter:
            command.extend(["-af", audio_filter])
    duration = len(indices) / fps
    command.extend(["-t", f"{duration:.9f}", str(output)])

    started = time.monotonic()
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert process.stdin is not None
    try:
        for source_index in indices:
            frame = cv2.imread(str(frame_path(frames_dir, source_index)), cv2.IMREAD_COLOR)
            if frame is None or frame.shape[:2] != (height, width):
                raise ValueError(f"bad source frame {frame_path(frames_dir, source_index)}")
            process.stdin.write(post_process(frame, source_index).tobytes())
        process.stdin.close()
        return_code = process.wait()
    except BaseException:
        process.stdin.close()
        process.terminate()
        process.wait()
        raise
    if return_code:
        raise RuntimeError(f"ffmpeg exited with {return_code}: {output}")
    return {
        "path": str(output),
        "sha256": sha256(output),
        "bytes": output.stat().st_size,
        "width": width,
        "height": height,
        "fps": fps,
        "frames": len(indices),
        "seconds": duration,
        "source_first": indices[0],
        "source_last": indices[-1],
        "source_stride": indices[1] - indices[0] if len(indices) > 1 else 0,
        "processing_seconds": round(time.monotonic() - started, 3),
        "audio": str(audio) if audio else None,
        "audio_seek": audio_seek,
        "audio_filter": audio_filter,
    }


def delivery_plan() -> dict[str, dict]:
    turn_first = TURN_START * MASTER_FPS
    turn_last_exclusive = (TURN_START + TURN_SECONDS) * MASTER_FPS
    return {
        "film": {"indices": list(range(0, FILM_SECONDS * MASTER_FPS, 4)), "fps": 24},
        "turn": {"indices": list(range(turn_first, turn_last_exclusive, 2)), "fps": 48},
        "quarter": {"indices": list(range(turn_first, turn_last_exclusive)), "fps": 24},
    }


def build(args: argparse.Namespace) -> None:
    frames_dir = args.frames.resolve()
    output_dir = args.output_dir.resolve()
    plan = delivery_plan()
    receipts = {
        "master_fps": MASTER_FPS,
        "finish": asdict(SETTINGS),
        "interpolation": False,
        "deliveries": {},
    }
    log_path=output_dir.parent/'logs'/'finish.json'
    if args.only and log_path.exists():
        receipts['deliveries']=json.loads(log_path.read_text())['deliveries']
    for name,conf in plan.items():
        if args.only and name not in args.only:continue
        opts={'film':{},'turn':{'audio_seek':TURN_START,'audio_filter':'alimiter=limit=0.92:latency=1'},
              'quarter':{'audio_seek':TURN_START,'audio_filter':'asetrate=12000,aresample=48000,lowpass=f=5500,volume=0.78,alimiter=limit=0.92:latency=1'}}
        receipts['deliveries'][name]=encode_video(
            frames_dir,conf['indices'],output_dir/(name+'.mp4'),conf['fps'],
            output_dir/('film.wav' if name=='film' else 'effects.wav'),ffmpeg=args.ffmpeg,**opts[name])
        print(name,receipts['deliveries'][name]['processing_seconds'],flush=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(receipts, ensure_ascii=False, indent=2))


def preview(args: argparse.Namespace) -> None:
    frame = cv2.imread(str(args.frame), cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError(f"could not decode {args.frame}")
    result = post_process(frame, args.index)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(args.output), result, [cv2.IMWRITE_JPEG_QUALITY, 96]):
        raise RuntimeError(f"could not write {args.output}")
    print(args.output)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    build_parser = subparsers.add_parser("build")
    build_parser.add_argument("--frames", type=Path, default=BASE / "outputs" / "frames")
    build_parser.add_argument("--output-dir", type=Path, default=BASE / "outputs")
    build_parser.add_argument("--ffmpeg", default="ffmpeg")
    build_parser.add_argument("--only",nargs="+",choices=("turn","film","quarter"))
    build_parser.set_defaults(function=build)
    preview_parser = subparsers.add_parser("preview")
    preview_parser.add_argument("--frame", type=Path, required=True)
    preview_parser.add_argument("--output", type=Path, required=True)
    preview_parser.add_argument("--index", type=int, default=0)
    preview_parser.set_defaults(function=preview)
    return parser.parse_args()


if __name__ == "__main__":
    parsed = parse_args()
    parsed.function(parsed)

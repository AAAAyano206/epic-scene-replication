"""Render A-camera packets with the Switchyard measured Gaussian outskirts."""

from __future__ import annotations

import argparse
import binascii
from pathlib import Path
import struct
import zlib

import numpy as np

from district import ASSET_PATH, DEFAULT_PLACEMENT, GaussianDistrict


def _save_png(path: Path, rgb: np.ndarray, alpha: np.ndarray) -> None:
    straight = np.divide(
        rgb,
        np.maximum(alpha[..., None], 1.0e-6),
        out=np.zeros_like(rgb),
        where=alpha[..., None] > 1.0e-6,
    )
    rgba = np.concatenate((straight, alpha[..., None]), axis=-1)
    encoded = np.clip(rgba * 255.0 + 0.5, 0, 255).astype(np.uint8)
    height, width = encoded.shape[:2]

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", binascii.crc32(kind + payload) & 0xFFFFFFFF)
        )

    scanlines = b"".join(b"\x00" + row.tobytes() for row in encoded)
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(scanlines, level=4))
        + chunk(b"IEND", b"")
    )


def packets(path: Path):
    if path.is_dir():
        found = sorted(path.glob("*.npz"))
        if not found:
            raise FileNotFoundError(f"No camera packets in {path}")
        yield from found
    elif path.is_file():
        yield path
    else:
        raise FileNotFoundError(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("camera", type=Path, help="NPZ packet written by write_camera_packet")
    parser.add_argument("output", type=Path, help="RGBA PNG or lossless RGB/alpha/depth NPZ")
    parser.add_argument("--asset", type=Path, default=ASSET_PATH)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--no-facades", action="store_true", help="render Helsinki aerial GS only")
    parser.add_argument("--start", type=int, help="first frame number to render, inclusive")
    parser.add_argument("--end", type=int, help="last frame number to render, exclusive")
    parser.add_argument("--frames", default="", help="comma-separated exact frame numbers")
    parser.add_argument(
        "--depth-frames",
        default="",
        help="comma-separated frame numbers that retain depth NPZ in batch mode",
    )
    parser.add_argument("--depth-all", action="store_true", help="retain depth NPZ for every frame")
    args = parser.parse_args()

    renderer = GaussianDistrict(
        args.asset,
        DEFAULT_PLACEMENT,
        args.device,
        include_facades=not args.no_facades,
    )
    camera_packets = list(packets(args.camera))
    if args.start is not None or args.end is not None:
        lower = -2**31 if args.start is None else args.start
        upper = 2**31 - 1 if args.end is None else args.end
        camera_packets = [path for path in camera_packets if lower <= int(path.stem) < upper]
    exact_frames = {int(value) for value in args.frames.split(",") if value.strip()}
    if exact_frames:
        camera_packets = [path for path in camera_packets if int(path.stem) in exact_frames]
    if not camera_packets:
        raise ValueError("Frame selection is empty")
    depth_frames = {int(value) for value in args.depth_frames.split(",") if value.strip()}
    batch = len(camera_packets) > 1 or args.camera.is_dir()
    if batch:
        args.output.mkdir(parents=True, exist_ok=True)
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
    for camera_path in camera_packets:
        with np.load(camera_path, allow_pickle=False) as packet:
            view = packet["view"]
            intrinsics = packet["K"]
            width = int(packet["width"])
            height = int(packet["height"])
            frame = int(packet["frame"])
        output = args.output / f"{frame:04d}.png" if batch else args.output
        rgb, alpha, depth = renderer.render(view, intrinsics, width, height)
        if output.suffix.lower() == ".png":
            _save_png(output, rgb, alpha)
            if not batch or args.depth_all or frame in depth_frames:
                np.savez_compressed(
                    output.with_suffix(".depth.npz"), frame=frame, depth=depth, alpha=alpha
                )
        elif output.suffix.lower() == ".npz":
            np.savez_compressed(output, frame=frame, rgb=rgb, alpha=alpha, depth=depth)
        else:
            raise ValueError("Output must end in .png or .npz")
        print(
            f"3DGS frame={frame} splats={renderer.count} size={width}x{height} "
            f"alpha_pixels={int(np.count_nonzero(alpha > 0.01))}",
            flush=True,
        )


if __name__ == "__main__":
    main()

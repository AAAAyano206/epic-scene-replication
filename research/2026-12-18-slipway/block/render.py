"""Render measured 3DGS RGBA and expected depth for camera packets."""
from __future__ import annotations

import argparse
import binascii
from pathlib import Path
import struct
import zlib

import numpy as np

from district import GaussianBlock, TorchPointBlock


def save_rgba(path: Path, rgb: np.ndarray, alpha: np.ndarray) -> None:
    straight = np.divide(rgb, np.maximum(alpha[..., None], 1e-6),
                         out=np.zeros_like(rgb), where=alpha[..., None] > 1e-6)
    rgba = np.clip(np.dstack((straight, alpha)) * 255.0 + 0.5, 0, 255).astype(np.uint8)

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(
            ">I", binascii.crc32(kind + payload) & 0xFFFFFFFF
        )

    height, width = rgba.shape[:2]
    scan = b"".join(b"\0" + row.tobytes() for row in rgba)
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(scan, 4)) + chunk(b"IEND", b"")
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("camera", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", default="cuda:7")
    parser.add_argument("--backend", choices=("gsplat", "torch-points"), default="gsplat")
    parser.add_argument("--depth-all", action="store_true")
    args = parser.parse_args()
    packets = sorted(args.camera.glob("*.npz")) if args.camera.is_dir() else [args.camera]
    if not packets:
        raise FileNotFoundError(f"no camera packets in {args.camera}")
    args.output.mkdir(parents=True, exist_ok=True)
    renderer = (GaussianBlock if args.backend == "gsplat" else TorchPointBlock)(args.device)
    for camera_path in packets:
        with np.load(camera_path, allow_pickle=False) as data:
            frame = int(data["frame"])
            width, height = int(data["width"]), int(data["height"])
            rgb, alpha, depth = renderer.render(data["view"], data["K"], width, height)
        save_rgba(args.output / f"{frame:04d}.png", rgb, alpha)
        if args.depth_all:
            np.savez_compressed(args.output / f"{frame:04d}.depth.npz", depth=depth, alpha=alpha)
        print(f"3DGS frame={frame} splats={renderer.count} alpha_pixels={int((alpha > .01).sum())}", flush=True)


if __name__ == "__main__":
    main()

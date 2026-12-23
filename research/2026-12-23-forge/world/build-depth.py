"""Reproduce W1's mistaken depth control from the Rebar F buffers.

This historical script is intentionally retained exactly enough to reproduce
W1.  It selected channel 0, which is object ID, while the renderer stores
camera depth in channel 2.  The resulting plane is an object silhouette
control submitted through the API's ``depth`` endpoint.  W2 corrects the
channel and is the valid depth experiment.
"""

from __future__ import annotations

import hashlib
import json
import subprocess as sp
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
BUFFERS = ROOT / ".runtime/rebar/support"
OUT = Path(__file__).resolve().parent / "controls"
W, H = 1344, 624


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(path: Path) -> sp.Popen[bytes]:
    return sp.Popen(
        [
            "ffmpeg", "-v", "error", "-y", "-f", "rawvideo",
            "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
            "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "5",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path),
        ],
        stdin=sp.PIPE,
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    files = sorted(BUFFERS.glob("support-*.png"))
    assert len(files) == 96, len(files)
    raw = [cv.imread(str(path), cv.IMREAD_UNCHANGED) for path in files]
    assert all(frame is not None and frame.shape == (H, W, 4) for frame in raw)

    # The renderer stores metric camera depth in B as z / 65 * 255 and alpha
    # as visibility.  A smooth ground prior gives Cosmos a stable horizon but
    # makes no claim about building geometry.
    rows = np.arange(H, dtype=np.float32)[:, None]
    ground_m = 130.0 - 124.0 * np.clip((rows - H * 0.38) / (H * 0.62), 0, 1) ** 1.35
    background = np.repeat(ground_m, W, axis=1)
    writer = encode(OUT / "depth.mp4")
    measurements = []
    masks = []
    decoded_hashes = set()
    for index in range(120):
        position = index * 24 / 30
        lo = min(int(position), 95)
        hi = min(lo + 1, 95)
        mix = position - lo
        a, b = raw[lo], raw[hi]
        visible = (a[:, :, 3] > 0) if mix < 0.5 else (b[:, :, 3] > 0)
        masks.append(visible)
        # W1 bug retained for reproducibility.  This is object ID, not z.
        za = a[:, :, 0].astype(np.float32) * 65 / 255
        zb = b[:, :, 0].astype(np.float32) * 65 / 255
        z = background.copy()
        z[visible] = ((1 - mix) * za + mix * zb)[visible]
        depth = np.rint(255 * np.clip((1 / np.maximum(z, 0.1) - 1 / 130) / (1 / 4 - 1 / 130), 0, 1) ** 0.64).astype(np.uint8)
        assert writer.stdin is not None
        writer.stdin.write(depth.tobytes())
        decoded_hashes.add(hashlib.sha256(depth.tobytes()).hexdigest())
        measurements.append((index, lo, hi, round(mix, 6), int(visible.sum()), float(z[visible].min()) if visible.any() else None))
    assert writer.stdin is not None
    writer.stdin.close()
    assert writer.wait() == 0
    # Visibility can remain unchanged across adjacent instants, especially at
    # the beginning.  Record that cadence instead of manufacturing changes.
    assert len(decoded_hashes) > 80, len(decoded_hashes)
    np.savez_compressed(OUT / "visible.npz", visible=np.stack(masks))
    (OUT / "measurements.json").write_text(
        json.dumps(
            {
                "source": str(BUFFERS.relative_to(ROOT)),
                "source_frames": 96,
                "source_fps": 24,
                "output_frames": 120,
                "output_fps": 30,
                "object_depth": "INVALID: channel 0 was object ID; channel 2 is z",
                "background_depth": "analytic horizon/ground prior; not measured street geometry",
                "unique_uncompressed_frames": len(decoded_hashes),
                "output_sha256": sha256(OUT / "depth.mp4"),
                "frames": measurements,
            },
            indent=2,
        )
        + "\n"
    )
    print(sha256(OUT / "depth.mp4"))


if __name__ == "__main__":
    main()

"""Build the corrected metric-depth control for Forge W2."""

from __future__ import annotations

import hashlib
import json
import subprocess as sp
from pathlib import Path

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / ".runtime/rebar/support"
OUT = Path(__file__).resolve().parent / "controls"
W, H = 1344, 624


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    source = [cv.imread(str(path), cv.IMREAD_UNCHANGED) for path in sorted(SOURCE.glob("support-*.png"))]
    assert len(source) == 96 and all(x is not None and x.shape == (H, W, 4) for x in source)
    rows = np.arange(H, dtype=np.float32)[:, None]
    background = np.repeat(130 - 124 * np.clip((rows - H * .38) / (H * .62), 0, 1) ** 1.35, W, 1)
    output = OUT / "depth.mp4"
    writer = sp.Popen([
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray",
        "-s", f"{W}x{H}", "-r", "30", "-i", "-", "-an", "-c:v", "libx264",
        "-preset", "fast", "-crf", "5", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ], stdin=sp.PIPE)
    masks, ids, hashes, frames = [], [], set(), []
    for index in range(120):
        position = index * 24 / 30
        lo, hi = min(int(position), 95), min(int(position) + 1, 95)
        fraction = position - lo
        left, right = source[lo], source[hi]
        pick = left if fraction < .5 else right
        visible = pick[:, :, 3] > 0
        # Buffer contract is ID, material class, metric camera z / 65, visibility.
        za = left[:, :, 2].astype(np.float32) * 65 / 255
        zb = right[:, :, 2].astype(np.float32) * 65 / 255
        z = background.copy()
        z[visible] = ((1 - fraction) * za + fraction * zb)[visible]
        plane = np.rint(255 * np.clip((1 / np.maximum(z, .1) - 1 / 130) / (1 / 4 - 1 / 130), 0, 1) ** .64).astype(np.uint8)
        assert writer.stdin is not None
        writer.stdin.write(plane.tobytes())
        masks.append(visible)
        ids.append(pick[:, :, 0])
        hashes.add(hashlib.sha256(plane.tobytes()).digest())
        frames.append({"index": index, "source": [lo, hi], "mix": round(fraction, 6), "visible_pixels": int(visible.sum())})
    assert writer.stdin is not None
    writer.stdin.close()
    assert writer.wait() == 0 and len(hashes) > 90
    np.savez_compressed(OUT / "geometry.npz", visible=np.stack(masks), ids=np.stack(ids))
    (OUT / "measurements.json").write_text(json.dumps({
        "buffer_contract": ["object_id", "material_class", "camera_z_over_65", "visibility"],
        "background": "analytic road/horizon prior; not measured street geometry",
        "source_frames": 96, "source_fps": 24, "output_frames": 120, "output_fps": 30,
        "unique_uncompressed_frames": len(hashes), "output_sha256": digest(output), "frames": frames,
    }, indent=2) + "\n")
    print(digest(output), len(hashes))


if __name__ == "__main__":
    main()

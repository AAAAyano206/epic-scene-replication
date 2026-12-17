"""Depth-aware aerial composite for the 3DGS district insert.

The Cycles plate carries the road, vehicles and the near procedural buildings.
The Gaussian layer contributes only where its depth passes the Cycles Z test.
Coverage and premultiplied colour receive the same subpixel filter.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2 as cv
import numpy as np


DEPTH_FAR_M = 650.0


def _read(path: Path, flags: int = cv.IMREAD_UNCHANGED) -> np.ndarray:
    image = cv.imread(str(path), flags)
    if image is None:
        raise FileNotFoundError(path)
    return image


def compose(base_path: Path, depth_path: Path, gaussian_path: Path,
            gaussian_depth_path: Path) -> tuple[np.ndarray, dict[str, float]]:
    base = _read(base_path, cv.IMREAD_COLOR).astype(np.float32)
    z16 = _read(depth_path, cv.IMREAD_UNCHANGED)
    gaussian = _read(gaussian_path, cv.IMREAD_UNCHANGED)
    if gaussian.shape[2] != 4 or z16.dtype != np.uint16:
        raise ValueError("expected BGRA 3DGS and uint16 Cycles depth")
    packet = np.load(gaussian_depth_path)
    alpha = packet["alpha"].astype(np.float32)
    gaussian_z = packet["depth"].astype(np.float32)
    cycles_z = z16.astype(np.float32) * (DEPTH_FAR_M / 65535.0)


    # The depth packet alpha has more precision than the 8-bit PNG alpha.
    valid = (alpha > 0.22) & (gaussian_z > 1)
    # The Cycles pass is in camera-axis metres. Feather only at occlusion edges.
    coverage = np.clip((cycles_z - gaussian_z + .42) * .90, 0., 1.)
    matte = np.where(valid, np.clip((alpha-.22)*1.18,0,.86)*coverage,0).astype(np.float32)
    colour = gaussian[:,:,:3].astype(np.float32) * .66 + np.array([47.,46.,45.],np.float32)
    blur = lambda arr: cv.GaussianBlur(arr,(0,0),.88)
    result = base * (1.-blur(matte)[:,:,None]) + blur(colour * matte[:,:,None])
    # Richer blacks for the longer aerial path. No duplication of buildings.
    height, width = result.shape[:2]
    scale=1.065
    matrix=cv.getRotationMatrix2D((width/2,height*.50),0.,scale)
    result=cv.warpAffine(result,matrix,(width,height),flags=cv.INTER_LANCZOS4)
    contribution=cv.warpAffine(matte,matrix,(width,height),flags=cv.INTER_LINEAR)
    result = (result-129.)*1.17+105.
    result[:,:,0]*=.989
    result[:,:,2]*=1.019
    result=np.clip(result,0.,255.).astype(np.uint8)
    metrics = {
        "visible_3dgs_fraction": round(float(np.mean(contribution > .12)), 6),
        "mean_contribution": round(float(contribution.mean()), 6),
        "optical_scale": scale,
    }
    return result, metrics


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--first", type=int, default=930)
    parser.add_argument("--end", type=int, default=995)
    args = parser.parse_args()
    root = args.workspace.resolve()
    cv.setNumThreads(1)
    output = root / "second"
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for frame in range(args.first, args.end):
        image, metrics = compose(
            root / "air3" / f"{frame:04d}.jpg",
            root / "air3" / "depth" / f"z{frame:04d}.png",
            root / "gs" / "sky2" / f"{frame:04d}.png",
            root / "gs" / "sky2" / f"{frame:04d}.depth.npz",
        )
        destination = output / f"{frame:04d}.jpg"
        if not cv.imwrite(str(destination), image, [cv.IMWRITE_JPEG_QUALITY, 98]):
            raise OSError(destination)
        rows.append({"frame": frame, **metrics})
    evidence = Path(__file__).resolve().parents[1] / "evidence" / "aerial.json"
    summary = {
        "schema": 1,
        "frames": len(rows),
        "first": args.first,
        "end_exclusive": args.end,
        "recommended_edit_first": max(args.first, 931),
        "recommended_edit_end_exclusive": min(args.end, 994),
        "edit_note": "Frames 0930 and 0994 contain shutter carry-over from the adjacent primary camera and must be trimmed.",
        "cycles_depth_far_m": DEPTH_FAR_M,
        "mean_visible_3dgs_fraction": round(float(np.mean([x["visible_3dgs_fraction"] for x in rows])), 6),
        "mean_opacity_after_crop": round(float(np.mean([x["mean_contribution"] for x in rows])), 6),
        "per_frame": rows,
    }
    evidence.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_frame"}))


if __name__ == "__main__":
    main()

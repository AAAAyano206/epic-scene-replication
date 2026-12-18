"""Fuse known-camera static RGBD into a synthetic Gaussian supplement."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def frame_cloud(rgb_path: Path, depth_path: Path, world: np.ndarray, lens: float,
                stride: int, voxel: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    bgr = cv2.imread(str(rgb_path), cv2.IMREAD_COLOR)
    depth16 = cv2.imread(str(depth_path), cv2.IMREAD_UNCHANGED)
    if bgr is None or depth16 is None:
        raise FileNotFoundError(rgb_path if bgr is None else depth_path)
    height, width = depth16.shape
    depth = depth16.astype(np.float32) * 650.0 / 65535.0
    yy, xx = np.mgrid[0:height:stride, 0:width:stride]
    z = depth[::stride, ::stride]
    focal = float(lens) * width / 36.0
    camera = np.stack(((xx + .5 - width*.5) * z / focal,
                       -(yy + .5 - height*.5) * z / focal, -z), axis=-1)
    point_grid = camera @ world[:3, :3].T + world[:3, 3]
    tangent_x = np.gradient(point_grid, axis=1)
    tangent_y = np.gradient(point_grid, axis=0)
    normal_grid = np.cross(tangent_x, tangent_y)
    normal_grid /= np.maximum(np.linalg.norm(normal_grid, axis=-1, keepdims=True), 1e-8)
    colour = bgr[::stride, ::stride, ::-1].astype(np.float32) / 255.0
    valid = (
        (z > .3) & (z < 648.0)
        & (point_grid[..., 0] >= 250) & (point_grid[..., 0] <= 475)
        & (point_grid[..., 1] >= 490) & (point_grid[..., 1] <= 715)
        & (point_grid[..., 2] >= -.8) & (point_grid[..., 2] <= 95)
        & np.isfinite(normal_grid).all(axis=-1)
    )
    point, colour, normal = point_grid[valid], colour[valid], normal_grid[valid]
    if not len(point):
        return point, colour, point
    # A voxel appears once per survey view before the cross-view vote.
    key = np.floor(point / voxel).astype(np.int32)
    _, unique = np.unique(key, axis=0, return_index=True)
    point, colour, normal = point[unique], colour[unique], normal[unique]
    return point.astype(np.float32), colour.astype(np.float32), normal.astype(np.float32)


def quaternion_from_z(normals: np.ndarray) -> np.ndarray:
    result = np.column_stack((1.0 + normals[:, 2], -normals[:, 1], normals[:, 0], np.zeros(len(normals))))
    opposite = result[:, 0] < 1e-4
    result[opposite] = np.array([0, 1, 0, 0], dtype=np.float32)
    result /= np.maximum(np.linalg.norm(result, axis=1, keepdims=True), 1e-8)
    return result.astype(np.float16)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("survey", type=Path)
    parser.add_argument("camera", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stride", type=int, default=3)
    parser.add_argument("--voxel", type=float, default=.16)
    parser.add_argument("--minimum-views", type=int, default=2)
    parser.add_argument("--clean-road", action="store_true", help="remove static lighting from the live carriageways")
    args = parser.parse_args()
    rgb_paths = sorted(args.survey.glob("*.jpg"))
    if not rgb_paths:
        raise FileNotFoundError(f"no survey frames in {args.survey}")
    with np.load(args.camera, allow_pickle=False) as camera:
        worlds, lenses = camera["world"], camera["lens"]
        points, colours, normals, views = [], [], [], []
        for view, rgb_path in enumerate(rgb_paths):
            frame = int(rgb_path.stem)
            local = frame - 6120
            point, colour, normal = frame_cloud(
                rgb_path, args.survey / "depth" / f"z{frame}.png",
                worlds[local], float(lenses[local]), args.stride, args.voxel,
            )
            points.append(point); colours.append(colour); normals.append(normal)
            views.append(np.full(len(point), view, dtype=np.int16))
    point = np.concatenate(points); colour = np.concatenate(colours)
    normal = np.concatenate(normals); view = np.concatenate(views)
    key = np.floor(point / args.voxel).astype(np.int32)
    order = np.lexsort((view, key[:, 2], key[:, 1], key[:, 0]))
    key, point, colour, normal, view = key[order], point[order], colour[order], normal[order], view[order]
    change = np.r_[True, np.any(key[1:] != key[:-1], axis=1)]
    group = np.cumsum(change) - 1
    count = np.bincount(group)
    position = np.zeros((len(count), 3), np.float64)
    rgb = np.zeros((len(count), 3), np.float64)
    surface_normal = np.zeros((len(count), 3), np.float64)
    np.add.at(position, group, point); np.add.at(rgb, group, colour); np.add.at(surface_normal, group, normal)
    position /= count[:, None]; rgb /= count[:, None]
    keep = count >= args.minimum_views
    position, rgb, count = position[keep].astype(np.float32), rgb[keep].astype(np.float32), count[keep]
    surface_normal = surface_normal[keep].astype(np.float32)
    surface_normal /= np.maximum(np.linalg.norm(surface_normal, axis=1, keepdims=True), 1e-8)
    # The optional comparison removes lighting baked by the static survey from
    # the live carriageway.  The release default retains static lighting so the
    # supplement matches the Blender set.  Dynamic shadows never enter either.
    if args.clean_road:
        road = (
            (np.abs(position[:, 2]) < .12)
            & ((np.abs(position[:, 0] - 340.0) < 14.1) | (np.abs(position[:, 1] - 640.0) < 14.1))
        )
        white_line = (rgb.min(axis=1) > .58) & ((rgb.max(axis=1) - rgb.min(axis=1)) < .17)
        yellow_line = (rgb[:, 0] > .48) & (rgb[:, 1] > .25) & (rgb[:, 2] < .24)
        asphalt = road & ~(white_line | yellow_line)
        variation = .014 * np.sin(position[:, 0] * .31 + position[:, 1] * .17)
        rgb[asphalt] = np.array([.285, .303, .322], np.float32) + variation[asphalt, None]
    scale = np.tile(np.array([args.voxel*.72, args.voxel*.72, args.voxel*.20], np.float16), (len(position), 1))
    opacity = np.clip(.46 + .075 * count, .54, .94).astype(np.float16)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        args.output, p=position, q=quaternion_from_z(surface_normal), scale=scale,
        a=opacity, rgb=rgb.astype(np.float16), source=np.full(len(position), 3, np.uint8),
    )
    report = {
        "schema": "slipway-static-rgbd-fusion-v1",
        "survey_views": len(rgb_paths), "input_samples": int(len(point)),
        "gaussians": int(len(position)), "voxel_m": args.voxel,
        "minimum_distinct_views": args.minimum_views,
        "road_colour": (
            "static lighting retained to match the Blender set"
            if not args.clean_road else
            "static shadows removed inside the x=340/y=640 carriageways; lane paint retained"
        ),
        "world_bounds_m": {"minimum": position.min(0).round(3).tolist(), "maximum": position.max(0).round(3).tolist()},
        "scope": "Synthetic Blender static set. No vehicles, vault, cables, debris, powder, traffic, tyre marks or dynamic shadows.",
    }
    args.output.with_suffix(".json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()

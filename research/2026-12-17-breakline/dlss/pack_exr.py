"""Convert Blender multilayer EXR frames into the existing NGX plane format."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

try:
    import OpenEXR
except ImportError as error:
    raise SystemExit("OpenEXR 3.x is required: python3 -m pip install OpenEXR==3.4.3") from error


CHANNELS = {
    "color": (("Combined", "Image"), ("R", "G", "B", "A")),
    "depth": (("Depth", "Z"), ("Z",)),
    "vector": (("Vector",), ("X", "Y", "Z", "W")),
}


def _find_channel(channels: dict, groups: tuple[str, ...], component: str) -> np.ndarray:
    matches = []
    for name, channel in channels.items():
        fields = name.split(".")
        if fields[-1] != component:
            continue
        if any(group in fields[:-1] for group in groups):
            matches.append((name, channel.pixels))
    if len(matches) != 1:
        names = ", ".join(sorted(channels))
        raise ValueError(
            f"expected one {groups}.{component} channel, found {[x[0] for x in matches]}; "
            f"available channels: {names}"
        )
    return np.asarray(matches[0][1])


def read_passes(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    exr = OpenEXR.File(str(path), separate_channels=True)
    channels = exr.channels(0)
    color_parts = [
        _find_channel(channels, CHANNELS["color"][0], component)
        for component in CHANNELS["color"][1]
    ]
    color = np.stack(color_parts, axis=-1).astype(np.float32)
    z = _find_channel(channels, CHANNELS["depth"][0], "Z").astype(np.float32)
    vector_parts = [
        _find_channel(channels, CHANNELS["vector"][0], component)
        for component in CHANNELS["vector"][1]
    ]
    vector = np.stack(vector_parts, axis=-1).astype(np.float32)
    return color, z, vector


def hardware_depth(view_z: np.ndarray, near: float, far: float) -> np.ndarray:
    """Map positive camera-space Z to the non-inverted [0, 1] depth NGX uses."""
    if not (math.isfinite(near) and math.isfinite(far) and 0 < near < far):
        raise ValueError(f"invalid clip planes {near}, {far}")
    safe = np.where(np.isfinite(view_z) & (view_z > 0), view_z, far)
    depth = far / (far - near) * (1.0 - near / np.maximum(safe, near))
    return np.clip(depth, 0.0, 1.0).astype("<f4")


def motion_current_to_previous(
    blender_vector: np.ndarray,
    current_sample: tuple[float, float],
    previous_sample: tuple[float, float],
    reset: bool,
) -> np.ndarray:
    """Convert Blender RG vectors to unjittered current-to-previous pixels.

    Blender X/Y describe previous-to-current motion.  X is positive toward
    image left and Y is positive toward image bottom.  For a horizontal-fit
    camera shift, the projection-jitter contribution after conversion is
    ``(current_x - previous_x, previous_y - current_y)``.
    """
    motion = np.empty((*blender_vector.shape[:2], 2), dtype=np.float32)
    motion[..., 0] = blender_vector[..., 0]
    motion[..., 1] = -blender_vector[..., 1]
    if reset:
        motion.fill(0.0)
    else:
        dx = current_sample[0] - previous_sample[0]
        dy = current_sample[1] - previous_sample[1]
        motion[..., 0] -= dx
        motion[..., 1] += dy
    return motion.astype("<f2")


def _validate_metadata(data: dict) -> None:
    required = {"schema", "width", "height", "output_width", "output_height", "fps", "frames"}
    missing = sorted(required - data.keys())
    if missing:
        raise ValueError(f"metadata is missing {missing}")
    if data["schema"] != 1:
        raise ValueError(f"unsupported schema {data['schema']}")
    if data.get("motion_blur") is not False:
        raise ValueError("motion_blur must be false for DLSS inputs")
    if data.get("color_space") != "scene_linear":
        raise ValueError("Combined input must be scene_linear, before AgX")
    if not data["frames"]:
        raise ValueError("metadata contains no frames")


def pack(input_dir: Path, output_dir: Path, metadata_path: Path) -> dict:
    data = json.loads(metadata_path.read_text())
    _validate_metadata(data)
    width, height = int(data["width"]), int(data["height"])
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    summaries = []
    previous_sample = (0.0, 0.0)
    for index, frame in enumerate(data["frames"]):
        stem = str(frame["stem"])
        if not stem or "/" in stem or "\\" in stem:
            raise ValueError(f"unsafe frame stem {stem!r}")
        source = input_dir / frame.get("exr", f"{stem}.exr")
        color, view_z, vector = read_passes(source)
        expected = (height, width)
        if color.shape != (*expected, 4) or view_z.shape != expected or vector.shape != (*expected, 4):
            raise ValueError(
                f"{source} pass shapes are color={color.shape}, z={view_z.shape}, vector={vector.shape}, "
                f"expected {expected}"
            )
        if not np.isfinite(color).all():
            raise ValueError(f"{source} color contains NaN or infinity")
        if np.isnan(view_z).any() or not np.isfinite(vector).all():
            raise ValueError(f"{source} depth or vector pass contains invalid values")
        sample = tuple(map(float, frame["sample_offset"]))
        reset = bool(frame.get("reset", index == 0)) or index == 0
        depth = hardware_depth(view_z, float(frame["clip_start"]), float(frame["clip_end"]))
        motion = motion_current_to_previous(vector, sample, previous_sample, reset)
        rgba = np.asarray(color, dtype="<f2")
        rgba.tofile(output_dir / f"{stem}.rgba")
        depth.tofile(output_dir / f"{stem}.depth")
        motion.tofile(output_dir / f"{stem}.mv")
        ngx_jitter = frame.get("ngx_jitter", [-sample[0], -sample[1]])
        manifest.append(f"{stem} {float(ngx_jitter[0]):.9f} {float(ngx_jitter[1]):.9f} {int(reset)}\n")
        summaries.append(
            {
                "stem": stem,
                "source": source.name,
                "reset": reset,
                "jitter": list(map(float, ngx_jitter)),
                "color_min": float(color[..., :3].min()),
                "color_max": float(color[..., :3].max()),
                "depth_min": float(depth.min()),
                "depth_max": float(depth.max()),
                "motion_p95": float(np.percentile(np.abs(motion.astype(np.float32)), 95)),
                "motion_max": float(np.abs(motion.astype(np.float32)).max()),
            }
        )
        previous_sample = sample
    (output_dir / "frames.txt").write_text("".join(manifest))
    result = {**{key: data[key] for key in ("width", "height", "output_width", "output_height", "fps")}, "frames": summaries}
    (output_dir / "input.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True, help="directory containing multilayer EXR frames")
    parser.add_argument("--output", type=Path, required=True, help="fresh NGX plane directory")
    parser.add_argument("--metadata", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        raise SystemExit(f"refusing non-empty output directory {args.output}")
    result = pack(args.input, args.output, args.metadata)
    print(json.dumps({"frames": len(result["frames"]), **{k: result[k] for k in ("width", "height", "output_width", "output_height", "fps")}}))


if __name__ == "__main__":
    main()

"""Watch a Cycles EXR sequence and atomically feed one persistent NGX run."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from pack_exr import _validate_metadata, hardware_depth, motion_current_to_previous, read_passes
from validate import _luma, direction_error


def atomic_plane(path: Path, values: np.ndarray) -> None:
    temporary = path.with_name(f".{path.name}.part")
    values.tofile(temporary)
    temporary.replace(path)


def wait_stable(path: Path, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    previous = -1
    stable = 0
    while time.monotonic() < deadline:
        try:
            size = path.stat().st_size
        except FileNotFoundError:
            size = -1
        if size > 0 and size == previous:
            stable += 1
            if stable >= 4:
                return
        else:
            stable = 0
        previous = size
        time.sleep(0.25)
    raise TimeoutError(f"timed out waiting for {path}")


def manifest(data: dict) -> str:
    lines = []
    for index, frame in enumerate(data["frames"]):
        stem = str(frame["stem"])
        sample = tuple(map(float, frame["sample_offset"]))
        jitter = frame.get("ngx_jitter", [-sample[0], -sample[1]])
        reset = bool(frame.get("reset", index == 0)) or index == 0
        lines.append(f"{stem} {float(jitter[0]):.9f} {float(jitter[1]):.9f} {int(reset)}\n")
    return "".join(lines)


def run(input_dir: Path, output_dir: Path, metadata_path: Path, timeout: float, consume: bool) -> dict:
    data = json.loads(metadata_path.read_text())
    _validate_metadata(data)
    width, height = int(data["width"]), int(data["height"])
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"refusing non-empty output directory {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "frames.txt").write_text(manifest(data))
    previous_sample = (0.0, 0.0)
    previous_luma = None
    summaries = []
    direction_pairs = 0
    direction_wins = 0
    for index, frame in enumerate(data["frames"]):
        stem = str(frame["stem"])
        source = input_dir / frame.get("exr", f"{stem}.exr")
        wait_stable(source, timeout)
        color, view_z, vector = read_passes(source)
        expected = (height, width)
        if color.shape != (*expected, 4) or view_z.shape != expected or vector.shape != (*expected, 4):
            raise ValueError(f"{source} has incompatible pass shapes")
        if not np.isfinite(color).all():
            raise ValueError(f"{source} color contains NaN or infinity")
        if np.isnan(view_z).any() or not np.isfinite(vector).all():
            raise ValueError(f"{source} depth or vector pass contains invalid values")
        sample = tuple(map(float, frame["sample_offset"]))
        reset = bool(frame.get("reset", index == 0)) or index == 0
        depth = hardware_depth(view_z, float(frame["clip_start"]), float(frame["clip_end"]))
        motion = motion_current_to_previous(vector, sample, previous_sample, reset)
        rgba = np.asarray(color, dtype="<f2")
        current_luma = _luma(rgba)
        summary = {
            "stem": stem,
            "source": source.name,
            "reset": reset,
            "motion_p95": float(np.percentile(np.abs(motion.astype(np.float32)), 95)),
            "motion_max": float(np.abs(motion.astype(np.float32)).max()),
        }
        if previous_luma is not None and not reset and summary["motion_max"] > 0.05:
            motion32 = motion.astype(np.float32)
            chosen = direction_error(previous_luma, current_luma, motion32, 1.0)
            reversed_error = direction_error(previous_luma, current_luma, motion32, -1.0)
            summary.update(warp_error=chosen, reversed_warp_error=reversed_error)
            direction_pairs += 1
            direction_wins += chosen < reversed_error
        atomic_plane(output_dir / f"{stem}.rgba", rgba)
        # Retain scene-linear colour for the disocclusion clamp. A hard link
        # survives NGX input consumption without a second full disk write.
        keep=output_dir / "source"
        keep.mkdir(exist_ok=True)
        (keep / f"{stem}.rgba").hardlink_to(output_dir / f"{stem}.rgba")
        atomic_plane(output_dir / f"{stem}.depth", depth)
        atomic_plane(output_dir / f"{stem}.mv", motion)
        if consume:
            # Never discard the only depth/vector copy until the NGX
            # processor has successfully written this frame.
            result=output_dir / f"{stem}.out"
            deadline=time.monotonic()+180
            while (not result.exists() or result.stat().st_size!=data['output_width']*data['output_height']*8):
                if time.monotonic()>deadline:raise TimeoutError(result)
                time.sleep(.04)
            source.unlink()
        summaries.append(summary)
        previous_sample = sample
        previous_luma = current_luma
        print("PACKED", stem, summary["motion_max"], flush=True)
    report = {
        **{key: data[key] for key in ("width", "height", "output_width", "output_height", "fps")},
        "direction_pairs": direction_pairs,
        "direction_wins": direction_wins,
        "direction_win_rate": direction_wins / direction_pairs if direction_pairs else None,
        "frames": summaries,
    }
    if direction_pairs >= 3 and report["direction_win_rate"] < 0.6:
        raise ValueError(f"motion direction failed {direction_wins}/{direction_pairs}")
    (output_dir / "input.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=21600)
    parser.add_argument("--consume-source", action="store_true")
    args = parser.parse_args()
    report = run(args.input, args.output, args.metadata, args.timeout, args.consume_source)
    print(json.dumps({"frames": len(report["frames"]), "direction_win_rate": report["direction_win_rate"]}))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Validate source-frame preservation, cut handling and slow-motion cadence."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

import build


HERE = Path(__file__).resolve().parent
def framehash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def decode_frame(capture: cv2.VideoCapture) -> np.ndarray:
    ok, frame = capture.read()
    if not ok:
        raise RuntimeError("video ended early")
    return frame


def small(frame: np.ndarray) -> np.ndarray:
    return cv2.resize(frame, (480, 225), interpolation=cv2.INTER_AREA)


def mae(a: np.ndarray, b: np.ndarray) -> float:
    return float(cv2.absdiff(a, b).mean())


def main(
    source_path: Path,
    output_path: Path,
    offset: int,
    report_path: Path,
    review_path: Path,
    source_label: str | None,
) -> None:
    cv2.setNumThreads(2)
    source = cv2.VideoCapture(str(source_path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    output = cv2.VideoCapture(str(output_path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    if not source.isOpened() or not output.isOpened():
        raise RuntimeError("cannot open source or output")

    source_errors: list[float] = []
    synthetic_steps: list[float] = []
    terminal_holds: list[float] = []
    cut_jumps: list[float] = []
    records: list[dict[str, object]] = []
    output_index = 0
    previous_shot_last: np.ndarray | None = None
    board_rows: list[np.ndarray] = []
    review_pairs = {4616, 4625, 4636, 4824, 4848, 4866, 4908, 4934}

    local_shots = tuple((start - offset, end - offset) for start, end in build.SHOTS)
    if any(start < 0 or end < start for start, end in local_shots):
        raise RuntimeError(f"offset {offset} does not contain all requested ranges")
    for shot_number, (start, end) in enumerate(local_shots, 87):
        source.set(cv2.CAP_PROP_POS_FRAMES, start)
        frame_a = decode_frame(source)
        if previous_shot_last is not None:
            # The first output of the new shot follows the four-frame terminal
            # hold. It must be a real cut and should not be a blended bridge.
            first = small(frame_a)
            cut_jumps.append(mae(previous_shot_last, first))
        for source_index in range(start, end):
            frame_b = decode_frame(source)
            quartet = [decode_frame(output) for _ in range(4)]
            original_a, generated = quartet[0], quartet[1:]
            source_small = small(frame_a)
            original_small = small(original_a)
            generated_small = [small(frame) for frame in generated]
            source_errors.append(mae(source_small, original_small))
            chain = [original_small, *generated_small, small(frame_b)]
            local_steps = [mae(a, b) for a, b in zip(chain, chain[1:])]
            synthetic_steps.extend(local_steps[:3])
            absolute_index = source_index + offset
            if absolute_index % 24 == 0 or absolute_index in review_pairs:
                records.append(
                    {
                        "shot": shot_number,
                        "source_pair": [absolute_index, absolute_index + 1],
                        "output_start": output_index,
                        "source_frame_mae": round(source_errors[-1], 4),
                        "quarter_step_mae": [round(value, 4) for value in local_steps],
                    }
                )
            if absolute_index in review_pairs:
                tiles = []
                for number, frame in enumerate(chain):
                    tile = cv2.resize(frame, (384, 180), interpolation=cv2.INTER_AREA)
                    cv2.putText(
                        tile,
                        f"{absolute_index} + {number}/4",
                        (8, 22),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.58,
                        (0, 0, 0),
                        3,
                        cv2.LINE_AA,
                    )
                    cv2.putText(
                        tile,
                        f"{absolute_index} + {number}/4",
                        (8, 22),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.58,
                        (255, 255, 255),
                        1,
                        cv2.LINE_AA,
                    )
                    tiles.append(tile)
                board_rows.append(np.hstack(tiles))
            frame_a = frame_b
            output_index += 4

        tail = [decode_frame(output) for _ in range(4)]
        tail_small = [small(frame) for frame in tail]
        source_errors.append(mae(small(frame_a), tail_small[0]))
        terminal_holds.extend(mae(tail_small[0], frame) for frame in tail_small[1:])
        previous_shot_last = tail_small[-1]
        output_index += 4

    if output.read()[0]:
        raise RuntimeError("output contains surplus frames")
    source.release()
    output.release()

    if output_index != 1720:
        raise RuntimeError(f"decoded {output_index} frames, expected 1720")
    if max(source_errors) >= 3.5:
        raise RuntimeError(f"encoded source-frame error too high: {max(source_errors):.3f}")
    # A repeated-frame slow-down would make all inserted steps zero. Motion is
    # expected throughout the selected action, so even the lower quartile must move.
    if float(np.percentile(synthetic_steps, 25)) <= 0.12:
        raise RuntimeError("too many generated intervals are repeated frames")
    if min(cut_jumps) <= float(np.percentile(synthetic_steps, 95)):
        raise RuntimeError("a camera cut no longer reads as a cut")

    review = np.vstack(board_rows)
    review_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(review_path), review, [cv2.IMWRITE_JPEG_QUALITY, 96]):
        raise RuntimeError("cannot write review board")
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-xerror",
            "-threads",
            "2",
            "-i",
            str(output_path),
            "-map",
            "0:v:0",
            "-f",
            "null",
            "-",
        ],
        check=True,
    )
    report = {
        "source": source_label or build.display_path(source_path),
        "output": build.display_path(output_path),
        "source_timeline_offset": offset,
        "output_sha256": framehash(output_path),
        "decoded_frames": output_index,
        "source_frames_represented": len(source_errors),
        "source_frame_decode_mae": {
            "mean": float(np.mean(source_errors)),
            "maximum": max(source_errors),
        },
        "inserted_quarter_step_mae": {
            "p25": float(np.percentile(synthetic_steps, 25)),
            "median": float(np.median(synthetic_steps)),
            "p95": float(np.percentile(synthetic_steps, 95)),
        },
        "cut_jump_mae": cut_jumps,
        "terminal_hold_decode_mae": {
            "maximum": max(terminal_holds),
            "note": "three encoded holds follow the last source frame of each shot; no cross-cut interpolation",
        },
        "full_decode": "passed",
        "sampled_pairs": records,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "sampled_pairs"}, indent=2))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=build.DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=build.DEFAULT_OUTPUT)
    parser.add_argument(
        "--offset",
        type=int,
        default=0,
        help="absolute timeline frame represented by source frame zero",
    )
    parser.add_argument("--report", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument(
        "--source-label",
        help="sanitized source description stored in the public report",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    output = args.output.resolve()
    report = args.report.resolve() if args.report else output.with_suffix(".check.json")
    review = args.review.resolve() if args.review else output.with_suffix(".review.jpg")
    main(args.source.resolve(), output, args.offset, report, review, args.source_label)

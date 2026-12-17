"""Decode every relevant source frame and verify the scoped cable repair."""

from __future__ import annotations

import json
from pathlib import Path

import cv2 as cv
import numpy as np

from cables import repair


cv.setNumThreads(1)
ROOT = Path(__file__).resolve().parents[1]


def inspect(name: str, active_until: int) -> dict[str, object]:
    capture = cv.VideoCapture(str(ROOT / "takes" / f"{name}.mp4"))
    if not capture.isOpened():
        raise RuntimeError(f"cannot open {name}")
    changed: list[int] = []
    inactive_changed: list[int] = []
    frame_index = 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        before = frame.copy()
        output = repair(name, frame_index, frame)
        if not np.array_equal(frame, before):
            raise AssertionError(f"{name} {frame_index}: input was modified in place")
        delta = cv.absdiff(before, output)
        count = int(np.count_nonzero(np.any(delta > 2, axis=2)))
        if frame_index <= active_until:
            if count == 0:
                raise AssertionError(f"{name} {frame_index}: active repair is empty")
            changed.append(count)
        elif count:
            inactive_changed.append(frame_index)
        frame_index += 1
    capture.release()
    if inactive_changed:
        raise AssertionError(f"{name}: changed inactive frames {inactive_changed}")
    return {
        "source_frames": frame_index,
        "active_first": 0,
        "active_last": active_until,
        "changed_pixels_min": min(changed),
        "changed_pixels_mean": round(float(np.mean(changed)), 2),
        "changed_pixels_max": max(changed),
        "inactive_frames_identical": frame_index - active_until - 1,
    }


def write_comparison() -> None:
    """Write four full-frame before/after rows for visual review."""

    rows = []
    for name, frame_index in (("mass", 0), ("mass", 60), ("sweep", 30), ("pivot", 48)):
        capture = cv.VideoCapture(str(ROOT / "takes" / f"{name}.mp4"))
        capture.set(cv.CAP_PROP_POS_FRAMES, frame_index)
        ok, frame = capture.read()
        capture.release()
        if not ok:
            raise RuntimeError(f"cannot read {name} {frame_index}")
        output = repair(name, frame_index, frame)
        pair = []
        for label, image in (("original", frame), ("repair", output)):
            tile = cv.resize(image, (672, 384), interpolation=cv.INTER_AREA)
            cv.rectangle(tile, (0, 0), (155, 30), (20, 20, 20), -1)
            cv.putText(
                tile,
                f"{label}  {name} {frame_index}",
                (8, 21),
                cv.FONT_HERSHEY_SIMPLEX,
                0.52,
                (240, 240, 240),
                1,
                cv.LINE_AA,
            )
            pair.append(tile)
        rows.append(np.hstack(pair))
    if not cv.imwrite(
        str(Path(__file__).with_name("comparison.jpg")),
        np.vstack(rows),
        [cv.IMWRITE_JPEG_QUALITY, 94],
    ):
        raise RuntimeError("cannot write comparison.jpg")


def write_sweep_erase_comparison() -> None:
    """Write native-resolution crops of the four reviewed sweep frames."""

    capture = cv.VideoCapture(str(ROOT / "takes" / "sweep.mp4"))
    if not capture.isOpened():
        raise RuntimeError("cannot open sweep")
    selected = {0, 22, 38, 47}
    columns = []
    frame_index = 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if frame_index in selected:
            output = repair("sweep", frame_index, frame)
            pair = []
            for label, image in (("original", frame), ("repair", output)):
                # Do not resize: the retained 860x220 crop exposes both the
                # braid and any flat erase band at source resolution.
                tile = image[330:550, 80:940].copy()
                cv.rectangle(tile, (0, 0), (190, 26), (20, 20, 20), -1)
                cv.putText(
                    tile,
                    f"{label} {frame_index}",
                    (7, 19),
                    cv.FONT_HERSHEY_SIMPLEX,
                    0.52,
                    (245, 245, 245),
                    1,
                    cv.LINE_AA,
                )
                pair.append(tile)
            columns.append(np.vstack(pair))
        frame_index += 1
    capture.release()
    if len(columns) != len(selected):
        raise RuntimeError("cannot read every reviewed sweep frame")
    if not cv.imwrite(
        str(Path(__file__).with_name("sweep-erase-comparison.jpg")),
        np.hstack(columns),
        [cv.IMWRITE_JPEG_QUALITY, 98],
    ):
        raise RuntimeError("cannot write sweep-erase-comparison.jpg")


def main() -> None:
    probe = np.zeros((768, 1344, 3), dtype=np.uint8)
    if repair("unrelated", 0, probe) is not probe:
        raise AssertionError("unrelated take must be returned by identity")
    report = {
        "mass": inspect("mass", 123),
        "sweep": inspect("sweep", 57),
        "pivot": inspect("pivot", 87),
        "non_target_take_identity": True,
    }
    destination = Path(__file__).with_name("validation.json")
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    write_comparison()
    write_sweep_erase_comparison()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

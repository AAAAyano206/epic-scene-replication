#!/usr/bin/env python3
"""Extract V1 cut evidence with one sequential, bounded-memory video pass.

The 74 numbered JPEGs are the first, middle and last delivered frames of each
edit.  Their numbering is the edit order, not the source-take number.  The
script also builds a small overview and a continuity-issue sheet from those
JPEGs.  It never reads the generated source takes or changes the V1 edit.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
V1 = HERE.parent / "2026-12-15-redline"
VIDEO = V1 / "outputs" / "film.mp4"
EDIT = V1 / "edit.json"
EVIDENCE = HERE / "evidence"
THUMBNAIL = (384, 180)
FPS = 24

# The issue sheet shows only delivered frames.  The paired edits are discussed
# in audit.md.  Labels identify edit order and source take without interpreting
# vehicle identity.
ISSUE_EDITS = (5, 8, 9, 10, 19, 20, 21, 26, 27, 29, 30, 31, 32, 33,
               36, 43, 44, 45, 49, 50, 51, 57, 59, 60, 62, 63, 65, 69)


def stamp(frame: np.ndarray, label: str) -> np.ndarray:
    """Return a labeled copy for secondary contact sheets only."""
    result = frame.copy()
    cv2.rectangle(result, (0, 0), (result.shape[1], 25), (8, 8, 8), -1)
    cv2.putText(
        result,
        label,
        (7, 18),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (245, 245, 245),
        1,
        cv2.LINE_AA,
    )
    return result


def grid(images: list[np.ndarray], columns: int, gap: int = 3) -> np.ndarray:
    """Lay equal-sized images into a compact neutral-grey contact sheet."""
    height, width = images[0].shape[:2]
    rows = (len(images) + columns - 1) // columns
    sheet = np.full(
        (rows * height + (rows - 1) * gap,
         columns * width + (columns - 1) * gap, 3),
        24,
        dtype=np.uint8,
    )
    for index, image in enumerate(images):
        row, column = divmod(index, columns)
        y = row * (height + gap)
        x = column * (width + gap)
        sheet[y:y + height, x:x + width] = image
    return sheet


def format_time(frame: int) -> str:
    seconds, subframe = divmod(frame, FPS)
    minute, second = divmod(seconds, 60)
    return f"{minute:02d}:{second:02d}.{subframe:02d}"


def main() -> None:
    edits = json.loads(EDIT.read_text(encoding="utf-8"))
    if len(edits) != 74:
        raise RuntimeError(f"expected 74 edits, got {len(edits)}")
    if sum(edit["frames"] for edit in edits) != 300 * FPS:
        raise RuntimeError("V1 edit is not exactly 300 seconds at 24 fps")

    targets: dict[int, list[tuple[int, int]]] = {}
    for edit_index, edit in enumerate(edits, start=1):
        start = edit["at"]
        count = edit["frames"]
        sample_frames = (start, start + count // 2, start + count - 1)
        for sample_index, frame_index in enumerate(sample_frames):
            targets.setdefault(frame_index, []).append((edit_index, sample_index))

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(VIDEO))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open {VIDEO}")
    actual_fps = cap.get(cv2.CAP_PROP_FPS)
    actual_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if abs(actual_fps - FPS) > 0.001 or actual_frames != 7200:
        raise RuntimeError(
            f"expected 7200 frames at 24 fps, got {actual_frames} at {actual_fps}"
        )

    collected: dict[int, list[np.ndarray | None]] = {
        index: [None, None, None] for index in range(1, len(edits) + 1)
    }
    for frame_index in range(actual_frames):
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError(f"decode stopped at delivered frame {frame_index}")
        if frame_index not in targets:
            continue
        resized = cv2.resize(frame, THUMBNAIL, interpolation=cv2.INTER_AREA)
        for edit_index, sample_index in targets[frame_index]:
            collected[edit_index][sample_index] = resized.copy()
    cap.release()

    for edit_index, images in collected.items():
        if any(image is None for image in images):
            raise RuntimeError(f"missing sample for edit {edit_index}")
        strip = np.concatenate(images, axis=1)  # type: ignore[arg-type]
        path = EVIDENCE / f"{edit_index:02d}.jpg"
        if not cv2.imwrite(str(path), strip, [cv2.IMWRITE_JPEG_QUALITY, 92]):
            raise RuntimeError(f"cannot write {path}")

    overview: list[np.ndarray] = []
    issue_images: list[np.ndarray] = []
    for edit_index, edit in enumerate(edits, start=1):
        middle = collected[edit_index][1]
        assert middle is not None
        label = f"{edit_index:02d} {format_time(edit['at'])} {edit['take']}"
        overview.append(stamp(middle, label))
        if edit_index in ISSUE_EDITS:
            issue_images.append(stamp(middle, label))
    cv2.imwrite(
        str(EVIDENCE / "overview.jpg"),
        grid(overview, columns=6),
        [cv2.IMWRITE_JPEG_QUALITY, 90],
    )
    cv2.imwrite(
        str(EVIDENCE / "issues.jpg"),
        grid(issue_images, columns=4),
        [cv2.IMWRITE_JPEG_QUALITY, 92],
    )
    print(
        f"decoded {actual_frames} frames once; wrote {len(edits)} strips, "
        f"overview.jpg and issues.jpg to {EVIDENCE}"
    )


if __name__ == "__main__":
    main()

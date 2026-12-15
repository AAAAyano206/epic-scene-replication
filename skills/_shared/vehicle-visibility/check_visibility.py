#!/usr/bin/env python3
"""Detect vehicles frame by frame and report left-subject border visibility risk."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import cv2
import numpy as np

CLASSES = (
    "person",
    "bicycle",
    "car",
    "motorcycle",
    "airplane",
    "bus",
    "train",
    "truck",
)
VEHICLE_CLASS_IDS = frozenset((2, 5, 7))
STRIDES = (8, 16, 32)
INPUT_SIZE = 640


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class YoloX:
    """Minimal OpenCV Zoo YOLOX runner for COCO vehicle classes."""

    def __init__(self, model: Path, confidence: float, nms: float) -> None:
        self.net = cv2.dnn.readNet(str(model))
        self.confidence = confidence
        self.nms = nms
        grids = []
        strides = []
        for stride in STRIDES:
            size = INPUT_SIZE // stride
            xv, yv = np.meshgrid(np.arange(size), np.arange(size))
            grid = np.stack((xv, yv), axis=2).reshape(1, -1, 2)
            grids.append(grid)
            strides.append(np.full((*grid.shape[:2], 1), stride))
        self.grids = np.concatenate(grids, axis=1)
        self.strides = np.concatenate(strides, axis=1)

    def detect(self, frame: np.ndarray) -> list[dict[str, object]]:
        height, width = frame.shape[:2]
        scale = min(INPUT_SIZE / height, INPUT_SIZE / width)
        resized = cv2.resize(frame, (round(width * scale), round(height * scale)))
        canvas = np.full((INPUT_SIZE, INPUT_SIZE, 3), 114, dtype=np.float32)
        canvas[: resized.shape[0], : resized.shape[1]] = cv2.cvtColor(
            resized, cv2.COLOR_BGR2RGB
        )
        blob = np.transpose(canvas, (2, 0, 1))[None]
        self.net.setInput(blob)
        output = self.net.forward(self.net.getUnconnectedOutLayersNames())[0][0]
        output[:, :2] = (output[:, :2] + self.grids[0]) * self.strides[0]
        output[:, 2:4] = np.exp(output[:, 2:4]) * self.strides[0]
        scores = output[:, 4:5] * output[:, 5:]
        classes = np.argmax(scores, axis=1)
        confidences = np.max(scores, axis=1)
        mask = np.isin(classes, tuple(VEHICLE_CLASS_IDS)) & (
            confidences >= self.confidence
        )
        centers = output[mask, :4]
        classes = classes[mask]
        confidences = confidences[mask]
        boxes = np.column_stack(
            (
                centers[:, 0] - centers[:, 2] / 2,
                centers[:, 1] - centers[:, 3] / 2,
                centers[:, 2],
                centers[:, 3],
            )
        )
        # COCO may label the same generated vehicle as both car and truck.
        # Class-agnostic NMS prevents that duplicate from occupying two of the
        # foreground target slots.
        keep = cv2.dnn.NMSBoxes(
            boxes.tolist(),
            confidences.tolist(),
            self.confidence,
            self.nms,
        )
        detections: list[dict[str, object]] = []
        for index in np.asarray(keep).reshape(-1):
            x, y, box_width, box_height = boxes[index] / scale
            detections.append(
                {
                    "class": CLASSES[int(classes[index])],
                    "confidence": round(float(confidences[index]), 4),
                    "box_xyxy": [
                        round(float(x), 2),
                        round(float(y), 2),
                        round(float(x + box_width), 2),
                        round(float(y + box_height), 2),
                    ],
                    "area_fraction": round(
                        float(box_width * box_height / (width * height)), 6
                    ),
                }
            )
        return detections


def contiguous_ranges(frames: list[int], fps: float) -> list[dict[str, object]]:
    if not frames:
        return []
    result = []
    start = previous = frames[0]
    for frame in frames[1:] + [frames[-1] + 2]:
        if frame != previous + 1:
            result.append(
                {
                    "start_frame": start,
                    "end_frame": previous,
                    "start_seconds": round(start / fps, 3),
                    "end_seconds": round(previous / fps, 3),
                }
            )
            start = frame
        previous = frame
    return result


def analyze(args: argparse.Namespace) -> dict[str, object]:
    video = args.video.resolve()
    model = args.model.resolve()
    if not video.is_file():
        raise FileNotFoundError(video)
    if not model.is_file():
        raise FileNotFoundError(f"model missing; run download_model.py: {model}")
    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise RuntimeError(f"cannot open video: {video}")
    fps = capture.get(cv2.CAP_PROP_FPS)
    total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    detector = YoloX(model, args.confidence, args.nms)
    frames = []
    border_frames = []
    clipped_frames = []
    missed_frames = []
    uncertain_frames = []
    min_margin = float("inf")
    started = time.monotonic()
    index = 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        detections = detector.detect(frame)
        # Ignore tiny distant traffic. The three foreground targets dominate this experiment.
        eligible = [
            item
            for item in detections
            if item["area_fraction"] >= args.min_area
            and (item["box_xyxy"][1] + item["box_xyxy"][3]) / 2
            >= height * args.min_center_y
        ]
        confident = [
            item for item in eligible if item["confidence"] >= args.uncertain_confidence
        ]
        # Prefer a complete high-confidence trio. Only admit weak detections when
        # fewer than three strong candidates exist, as can happen at night.
        foreground = confident if len(confident) >= args.target_count else eligible
        foreground = sorted(
            foreground, key=lambda item: item["area_fraction"], reverse=True
        )[: args.target_count]
        foreground.sort(key=lambda item: item["box_xyxy"][0])
        left = foreground[0] if foreground else None
        state = "detected"
        uncertainty_reasons = []
        if left is None:
            state = "missed"
            missed_frames.append(index)
        else:
            margin = float(left["box_xyxy"][0])
            min_margin = min(min_margin, margin)
            left["left_margin_px"] = round(margin, 2)
            if margin <= 0:
                state = "predicted_clipped"
                clipped_frames.append(index)
            elif margin <= args.border_margin:
                state = "border_risk"
                border_frames.append(index)
            if left["confidence"] < args.uncertain_confidence:
                uncertainty_reasons.append("low_left_subject_confidence")
        if len(foreground) != args.target_count:
            uncertainty_reasons.append("foreground_count_mismatch")
        if uncertainty_reasons:
            uncertain_frames.append(index)
        frames.append(
            {
                "frame": index,
                "seconds": round(index / fps, 3),
                "state": state,
                "left_subject": left,
                "foreground_count": len(foreground),
                "foreground": foreground,
                "uncertain": bool(uncertainty_reasons),
                "uncertainty_reasons": uncertainty_reasons,
                "detections": detections,
            }
        )
        index += 1
    capture.release()
    uncertain_frames = sorted(set(uncertain_frames))
    if index != total:
        raise RuntimeError(f"decoded {index} of {total} frames")
    return {
        "schema_version": 1,
        "input": {
            "path": str(video),
            "sha256": file_sha256(video),
            "width": width,
            "height": height,
            "fps": fps,
            "frames": total,
        },
        "detector": {
            "name": "OpenCV Zoo YOLOX-S INT8, COCO",
            "model_sha256": file_sha256(model),
            "opencv": cv2.__version__,
            "confidence": args.confidence,
            "uncertain_confidence": args.uncertain_confidence,
            "nms": args.nms,
            "min_area_fraction": args.min_area,
            "min_center_y_fraction": args.min_center_y,
        },
        "policy": {
            "target_count": args.target_count,
            "left_subject": "leftmost of the largest foreground vehicle detections",
            "border_margin_px": args.border_margin,
            "missed_means": "no eligible left-subject detection; cropping is not inferred",
            "predicted_clipped_means": "a detection exists and its predicted left edge is at or beyond the frame edge",
            "border_risk_means": "a detection exists and its predicted left edge is inside the frame but within the margin",
        },
        "summary": {
            "decoded_frames": total,
            "border_risk_frames": len(border_frames),
            "border_risk_ranges": contiguous_ranges(border_frames, fps),
            "predicted_clipped_frames": len(clipped_frames),
            "predicted_clipped_ranges": contiguous_ranges(clipped_frames, fps),
            "missed_frames": len(missed_frames),
            "missed_ranges": contiguous_ranges(missed_frames, fps),
            "uncertain_frames": len(uncertain_frames),
            "uncertain_ranges": contiguous_ranges(uncertain_frames, fps),
            "minimum_predicted_left_margin_px": None
            if min_margin == float("inf")
            else round(min_margin, 2),
            "elapsed_seconds": round(time.monotonic() - started, 3),
        },
        "frames": frames,
    }


def main() -> None:
    default_model = Path(__file__).resolve().parent / ".runtime/yolox.onnx"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model", type=Path, default=default_model)
    parser.add_argument("--confidence", type=float, default=0.18)
    parser.add_argument("--uncertain-confidence", type=float, default=0.35)
    parser.add_argument("--nms", type=float, default=0.5)
    parser.add_argument("--border-margin", type=int, default=12)
    parser.add_argument("--target-count", type=int, default=3)
    parser.add_argument("--min-area", type=float, default=0.001)
    parser.add_argument("--min-center-y", type=float, default=0.28)
    args = parser.parse_args()
    if not (0 < args.confidence <= args.uncertain_confidence <= 1):
        parser.error(
            "confidence thresholds must satisfy 0 < confidence <= uncertain <= 1"
        )
    if args.output.resolve() == args.video.resolve():
        parser.error("output must differ from input")
    report = analyze(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Compare local vehicle detections with same-frame previs projections."""

from __future__ import annotations

import argparse
import importlib.util
import json
import time
from pathlib import Path

import cv2

IOU_THRESHOLD = 0.3
MERGE_IOU = 0.5
CROP_MIN_COUNT = 5
CROP_X_RANGE = (0.25, 0.75)


def load_shared_detector():
    shared = (
        Path(__file__).resolve().parents[1]
        / "_shared/vehicle-visibility/check_visibility.py"
    )
    spec = importlib.util.spec_from_file_location("vehicle_visibility", shared)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import detector: {shared}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def iou(first, second):
    ax1, ay1, ax2, ay2 = first
    bx1, by1, bx2, by2 = second
    overlap = max(0, min(ax2, bx2) - max(ax1, bx1)) * max(
        0, min(ay2, by2) - max(ay1, by1)
    )
    union = (
        max(0, ax2 - ax1) * max(0, ay2 - ay1)
        + max(0, bx2 - bx1) * max(0, by2 - by1)
        - overlap
    )
    return overlap / union if union else 0.0


def merge_detections(detections):
    kept = []
    for item in sorted(detections, key=lambda value: value["confidence"], reverse=True):
        if all(iou(item["box_xyxy"], other["box_xyxy"]) < MERGE_IOU for other in kept):
            kept.append(item)
    return kept


def detect_frame(detector, frame, use_crop):
    detections = [dict(item, source="full") for item in detector.detect(frame)]
    if use_crop:
        width = frame.shape[1]
        left = round(width * CROP_X_RANGE[0])
        right = round(width * CROP_X_RANGE[1])
        for item in detector.detect(frame[:, left:right]):
            shifted = dict(item)
            shifted["box_xyxy"] = [
                round(item["box_xyxy"][0] + left, 2),
                item["box_xyxy"][1],
                round(item["box_xyxy"][2] + left, 2),
                item["box_xyxy"][3],
            ]
            shifted["area_fraction"] = round(
                item["area_fraction"] * (right - left) / width, 6
            )
            shifted["source"] = "center_crop"
            detections.append(shifted)
    return merge_detections(detections)


def expected_objects(row):
    return [
        {
            "id": int(values[0]),
            "box_xyxy": [
                float(values[1]),
                float(values[2]),
                float(values[1] + values[3]),
                float(values[2] + values[4]),
            ],
            "area": float(values[5]),
        }
        for values in row["objects"]
    ]


def match(expected, detected):
    candidates = sorted(
        (
            (
                iou(target["box_xyxy"], observation["box_xyxy"]),
                target_index,
                detection_index,
            )
            for target_index, target in enumerate(expected)
            for detection_index, observation in enumerate(detected)
        ),
        reverse=True,
    )
    used_targets = set()
    used_detections = set()
    matches = []
    for score, target_index, detection_index in candidates:
        if score < IOU_THRESHOLD:
            break
        if target_index in used_targets or detection_index in used_detections:
            continue
        used_targets.add(target_index)
        used_detections.add(detection_index)
        matches.append(
            {
                "expected_id": expected[target_index]["id"],
                "detection_index": detection_index,
                "iou": round(score, 4),
            }
        )
    return sorted(matches, key=lambda item: item["expected_id"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("expected", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    module = load_shared_detector()
    model = Path(module.__file__).resolve().parent / ".runtime/yolox.onnx"
    if not args.video.is_file() or not args.expected.is_file() or not model.is_file():
        parser.error("video, expected JSON, and shared .runtime/yolox.onnx must exist")
    data = json.loads(args.expected.read_text())
    rows = data.get("rows", [])
    if len(rows) != 144 or [row.get("frame") for row in rows] != list(range(144)):
        parser.error("expected JSON must contain rows for frames 0..143")
    counts = {len(row.get("objects", [])) for row in rows}
    if len(counts) != 1 or next(iter(counts)) not in {3, 5, 10, 20}:
        parser.error("each frame must contain a constant 3, 5, 10, or 20 objects")
    expected_count = len(rows[0]["objects"])
    expected_ids = sorted(int(values[0]) for values in rows[0]["objects"])
    if len(set(expected_ids)) != expected_count or any(
        sorted(int(values[0]) for values in row["objects"]) != expected_ids
        for row in rows
    ):
        parser.error("object IDs must be unique and constant across all frames")
    use_crop = expected_count >= CROP_MIN_COUNT
    capture = cv2.VideoCapture(str(args.video))
    if not capture.isOpened():
        parser.error(f"cannot open video: {args.video}")
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = capture.get(cv2.CAP_PROP_FPS)
    detector = module.YoloX(model, confidence=0.12 if use_crop else 0.18, nms=0.5)
    frames = []
    hits_by_id = {target_id: 0 for target_id in expected_ids}
    ious_by_id = {target_id: [] for target_id in expected_ids}
    started = time.monotonic()
    for frame_index, row in enumerate(rows):
        ok, frame = capture.read()
        if not ok:
            parser.error(f"video ended before frame {frame_index}")
        expected = expected_objects(row)
        detections = detect_frame(detector, frame, use_crop)
        matches = match(expected, detections)
        for item in matches:
            hits_by_id[item["expected_id"]] += 1
            ious_by_id[item["expected_id"]].append(item["iou"])
        frames.append(
            {
                "frame": frame_index,
                "seconds": round(frame_index / fps, 3),
                "expected": expected,
                "detections": detections,
                "matches": matches,
                "expected_count": expected_count,
                "detected_count": len(detections),
                "matched_count": len(matches),
                "count_error": len(detections) - expected_count,
                "coverage": round(len(matches) / expected_count, 6),
            }
        )
    extra, _ = capture.read()
    capture.release()
    if extra:
        parser.error("video contains more than 144 decodable frames")
    instances = expected_count * len(frames)
    matched = sum(len(frame["matches"]) for frame in frames)
    per_id = {
        str(target_id): {
            "matched_frames": hits,
            "total_frames": len(frames),
            "coverage": round(hits / len(frames), 6),
            "mean_matched_iou": round(sum(ious_by_id[target_id]) / hits, 6)
            if hits
            else None,
        }
        for target_id, hits in hits_by_id.items()
    }
    main_ids = expected_ids[:3]
    main_hits = sum(hits_by_id[target_id] for target_id in main_ids)
    all_ious = [score for scores in ious_by_id.values() for score in scores]
    report = {
        "schema_version": 1,
        "input": {
            "video": str(args.video.resolve()),
            "video_sha256": module.file_sha256(args.video),
            "expected": str(args.expected.resolve()),
            "expected_sha256": module.file_sha256(args.expected),
            "width": width,
            "height": height,
            "fps": fps,
            "frames": len(frames),
            "expected_count": expected_count,
        },
        "policy": {
            "meaning": "same-frame spatial coverage, not vehicle identity",
            "match": "greedy one-to-one pairs in descending IoU",
            "iou_threshold": IOU_THRESHOLD,
            "box_coordinates": "pixel xyxy; expected converted from id,x,y,w,h,area",
            "detector_confidence": detector.confidence,
            "cross_source_merge_iou": MERGE_IOU,
            "center_crop_enabled": use_crop,
            "center_crop_x_fraction": list(CROP_X_RANGE) if use_crop else None,
            "known_error": "detector boxes and render mask bounds differ; occlusion, tiny distant cars, stylization, glare, and crop-edge truncation can lower IoU",
        },
        "detector": {
            "name": "OpenCV Zoo YOLOX-S INT8, COCO",
            "model_sha256": module.file_sha256(model),
            "opencv": cv2.__version__,
            "confidence": detector.confidence,
            "nms": detector.nms,
        },
        "summary": {
            "expected_instances": instances,
            "detected_instances": sum(frame["detected_count"] for frame in frames),
            "matched_instances": matched,
            "spatial_coverage": round(matched / instances, 6),
            "mean_matched_iou": round(sum(all_ious) / len(all_ious), 6)
            if all_ious
            else None,
            "main_3_ids": main_ids,
            "main_3_matched_instances": main_hits,
            "main_3_spatial_coverage": round(main_hits / (3 * len(frames)), 6),
            "exact_count_frames": sum(frame["count_error"] == 0 for frame in frames),
            "mean_absolute_count_error": round(
                sum(abs(frame["count_error"]) for frame in frames) / len(frames), 6
            ),
            "per_id": per_id,
            "elapsed_seconds": round(time.monotonic() - started, 3),
        },
        "frames": frames,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()

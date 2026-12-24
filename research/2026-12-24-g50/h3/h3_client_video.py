#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
import sys
import time
import urllib.request


def request_json(url, payload=None, timeout=7200):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def image_condition(path, role, frame_index=None):
    condition = {
        "type": "image",
        "uri": path.resolve().as_uri(),
        "role": role,
    }
    if frame_index is not None:
        condition["frame_index"] = frame_index
    return condition


def build_conditions(args):
    references = args.reference or []
    if args.task == "t2va":
        if references or args.first_frame or args.last_frame:
            raise ValueError("t2va does not accept reference images or keyframes")
        return []
    if args.task == "fl2va":
        if len(references) > 1:
            raise ValueError("fl2va accepts only one legacy --reference; use --first-frame and --last-frame instead")
        if references and args.first_frame:
            raise ValueError("use either --reference or --first-frame for the fl2va first frame")
        conditions = [
            image_condition(path, "keyframe", 0) for path in references
        ]
        if args.first_frame:
            conditions.append(image_condition(args.first_frame, "keyframe", 0))
        if args.last_frame:
            conditions.append(image_condition(args.last_frame, "keyframe", -1))
        if not conditions:
            raise ValueError("fl2va requires --first-frame, --last-frame, or legacy --reference")
        return conditions
    if not references:
        raise ValueError("ref2va requires at least one --reference")
    conditions = [
        image_condition(path, "reference") for path in references
    ]
    if args.first_frame:
        conditions.append(image_condition(args.first_frame, "keyframe", 0))
    if args.last_frame:
        conditions.append(image_condition(args.last_frame, "keyframe", -1))
    for video in args.video_reference or []:
        conditions.append({"type": "video", "uri": video.resolve().as_uri(), "role": "reference"})
    return conditions


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("prompt")
    parser.add_argument("--task", choices=["t2va", "fl2va", "ref2va"], default="t2va")
    parser.add_argument("--reference", type=Path, action="append", default=[])
    parser.add_argument("--first-frame", type=Path)
    parser.add_argument("--last-frame", type=Path)
    parser.add_argument("--video-reference", type=Path, action="append", default=[])
    parser.add_argument("--seconds", type=int, default=5)
    parser.add_argument("--aspect-ratio", default="16:9")
    parser.add_argument("--seed", type=int, default=1101)
    parser.add_argument("--url", required=True, help="Base URL of your own H3 server")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    try:
        conditions = build_conditions(args)
    except ValueError as exc:
        parser.error(str(exc))

    payload = {
        "model": "MiniMaxAI/MiniMax-H3",
        "prompt": args.prompt,
        "seconds": args.seconds,
        "task": args.task,
        "conditions": conditions,
        "target": {
            "short_edge": 768,
            "aspect_ratio": args.aspect_ratio,
            "duration_seconds": float(args.seconds),
        },
        "num_outputs_per_prompt": 1,
        "quality": "exact",
        "num_inference_steps": 14,
        "flow_shift": 3.8,
        "audio_flow_shift": 3.0,
        "seed": args.seed,
    }
    job = request_json(f"{args.url}/v1/videos", payload)
    job_id = job["id"]
    print(f"Video job: {job_id}", flush=True)

    deadline = time.monotonic() + 14400
    while time.monotonic() < deadline:
        job = request_json(f"{args.url}/v1/videos/{job_id}", timeout=60)
        if job["status"] == "completed":
            break
        if job["status"] == "failed":
            raise RuntimeError(json.dumps(job, ensure_ascii=False))
        time.sleep(2)
    else:
        raise TimeoutError(f"Video job {job_id} did not finish within four hours")

    output = args.output or Path(__file__).resolve().parent / "outputs" / f"h3-{args.task}.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(f"{args.url}/v1/videos/{job_id}/content", timeout=300) as response:
        output.write_bytes(response.read())
    print(output)
    try:
        meta_path = output.parent.parent / "logs" / f"{output.stem}.jobmeta.json"
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(json.dumps(job, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(f"jobmeta save skipped: {exc}", file=sys.stderr)


if __name__ == "__main__":
    main()

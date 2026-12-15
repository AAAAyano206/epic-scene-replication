"""Submit one conditioned H3 take to an idle worker on the existing deployment."""

import base64
import binascii
import fcntl
import hashlib
import json
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path.home() / "work/minimax-h3-deployment"
sys.path[:0] = [str(ROOT / "h3_bridge"), str(ROOT)]

import bridge
from submit_video import request_json, select_worker


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_source(item):
    try:
        data = base64.b64decode(item["base64"], validate=True)
    except (KeyError, ValueError, binascii.Error) as error:
        raise ValueError("Invalid source encoding") from error
    if not data or sha(data) != item.get("sha256"):
        raise ValueError("Source hash mismatch")
    name = item.get("name")
    if not isinstance(name, str) or Path(name).name != name:
        raise ValueError("Source name must be a basename")


def submit(request):
    text = request["text"]
    seed = int(request["seed"])
    steps = int(request["steps"])
    frames = request.get("frames") or []
    has_video = bool(request.get("video"))
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Prompt is empty")
    if has_video == bool(frames) or frames and len(frames) not in (1, 2):
        raise ValueError("Provide a video, a first frame, or a first/last pair")
    if steps not in (4, 8) or has_video and steps != 4:
        raise ValueError("Reference video requires 4 steps; anchors allow 4 or 8")
    if not 0 <= seed < 2**64:
        raise ValueError("Seed is outside the unsigned 64-bit range")
    content = [{"type": "text", "text": text}]
    sources = []
    if has_video:
        item = request["video"]
        verify_source(item)
        raw = item["base64"]
        content.append(
            {
                "type": "video_url",
                "role": "reference_video",
                "video_url": {"url": "data:video/mp4;base64," + raw},
            }
        )
        sources.append(
            {"role": "reference_video", "name": item["name"], "sha256": item["sha256"]}
        )
    else:
        for role, item in zip(("first_frame", "last_frame"), frames):
            verify_source(item)
            content.append(
                {
                    "type": "image_url",
                    "role": role,
                    "image_url": {"url": "data:image/png;base64," + item["base64"]},
                }
            )
            sources.append(
                {"role": role, "name": item["name"], "sha256": item["sha256"]}
            )
    body = {
        "model": "MiniMax-H3",
        "content": content,
        "duration": 6,
        "ratio": "16:9",
        "resolution": "native",
        "local_options": {
            "preset": "native",
            "ratio": "16:9",
            "width": 1344,
            "height": 768,
            "steps": steps,
            "seed": str(seed),
        },
    }
    spec = bridge.validate(body)
    tag = "curve_" + uuid.uuid4().hex
    with (ROOT / "runtime/submit.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        worker = select_worker(json.loads((ROOT / "instances.json").read_text()))
        port = worker["port"]
        if any(request_json(port, "/queue").values()):
            sys.exit("No idle worker. No POST sent.")
        worker_input = ROOT / "instances" / ("worker-" + str(worker["id"])) / "input"
        with tempfile.TemporaryDirectory() as tmp:
            staged = bridge.stage_assets(spec["assets"], Path(tmp))
            spec["assets"] = bridge.prepare_assets(
                staged, Path(tmp), worker_input, tag[6:]
            )
        graph = bridge.make_workflow(spec, tag)
        graph["prompt"]["5"]["inputs"]["npu_count"] = str(len(worker["devices"]))
        event = {
            "worker": worker["id"],
            "port": port,
            "seed": seed,
            "steps": steps,
            "filename_prefix": "h3_" + tag,
            "submitted_ms": int(time.time() * 1000),
            "prompt_sha256": sha(text.encode()),
            "source_assets": sources,
        }
        print(
            json.dumps({"intent": event, "spec": spec}, ensure_ascii=False), flush=True
        )
        reply = request_json(port, "/prompt", graph)
        event["prompt_id"] = reply["prompt_id"]
        print(json.dumps(event, ensure_ascii=False), flush=True)
        with (ROOT / "runtime/submissions.jsonl").open("a") as log:
            print(
                json.dumps(
                    dict(
                        event,
                        devices=worker["devices"],
                        output_directory=worker["output_directory"],
                    ),
                    ensure_ascii=False,
                ),
                file=log,
            )


if __name__ == "__main__":
    submit(json.load(sys.stdin))

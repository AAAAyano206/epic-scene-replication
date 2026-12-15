"""Run on the existing ModelArts deployment. Submit ONE new H3 take on an idle worker."""

import fcntl
import hashlib
import json
import sys
import tempfile
import time
import uuid
from pathlib import Path

root = Path.home() / "work/minimax-h3-deployment"
sys.path[:0] = [str(root / "h3_bridge"), str(root)]
import bridge
from submit_video import request_json, select_worker


def submit(text, seed, frames):
    content = [{"type": "text", "text": text}]
    for role, frame in zip(("first_frame", "last_frame"), frames):
        content.append(
            {
                "type": "image_url",
                "role": role,
                "image_url": {"url": "data:image/png;base64," + frame},
            }
        )
    spec = bridge.validate(
        {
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
                "steps": 8,
                "seed": str(seed),
            },
        }
    )
    tag = "chase_" + uuid.uuid4().hex
    with (root / "runtime/submit.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        worker = select_worker(json.loads((root / "instances.json").read_text()))
        port = worker["port"]
        if any(request_json(port, "/queue").values()):
            sys.exit("No idle worker. No POST sent.")
        if frames:
            worker_input = (
                root / "instances" / ("worker-" + str(worker["id"])) / "input"
            )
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
            "filename_prefix": "h3_" + tag,
            "submitted_ms": int(time.time() * 1000),
            "prompt_sha256": hashlib.sha256(text.encode()).hexdigest(),
        }
        print(
            json.dumps({"intent": event, "spec": spec}, ensure_ascii=False), flush=True
        )
        reply = request_json(port, "/prompt", graph)
        event["prompt_id"] = reply["prompt_id"]
        print(json.dumps(event), flush=True)
        with (root / "runtime/submissions.jsonl").open("a") as log:
            print(
                json.dumps(
                    dict(
                        event,
                        devices=worker["devices"],
                        output_directory=worker["output_directory"],
                    )
                ),
                file=log,
            )


if __name__ == "__main__":
    data = json.load(sys.stdin)
    submit(data["text"], int(sys.argv[1]), data["frames"])

"""Read one previously submitted H3 task. Write JSON + newline + original MP4 to stdout."""

import hashlib
import json
import sys
import uuid
from pathlib import Path

ROOT = Path.home() / "work/minimax-h3-deployment"
sys.path.insert(0, str(ROOT))
from submit_video import request_json


def collect(port, task_id, prefix):
    worker = next(
        w
        for w in json.loads((ROOT / "instances.json").read_text())
        if w["port"] == port
    )
    entry = request_json(port, "/history/" + str(uuid.UUID(task_id))).get(task_id)
    if not entry:
        queue = request_json(port, "/queue")
        state = next(
            (k for k, v in queue.items() if any(i[1] == task_id for i in v)), "unknown"
        )
        return {"state": state}, b""
    status = entry["status"]
    events = status["messages"]
    times = {k: v["timestamp"] for k, v in events if "timestamp" in v}
    if status["status_str"] != "success" or not status["completed"]:
        err = next(
            (
                v.get("exception_message", "")
                for k, v in events
                if k == "execution_error"
            ),
            "",
        )
        return {
            "state": status["status_str"],
            "message": err[:500],
            "events_ms": times,
        }, b""
    base = Path(worker["output_directory"]).resolve()
    for node in entry["outputs"].values():
        for group in node.values():
            if not isinstance(group, list):
                continue
            for item in group:
                if not isinstance(item, dict) or item.get("type") != "output":
                    continue
                filename = item.get("filename", "")
                if not (
                    filename.startswith(prefix + "_") and filename.endswith(".mp4")
                ):
                    continue
                src = (base / item.get("subfolder", "") / filename).resolve()
                if not src.is_relative_to(base):
                    raise RuntimeError("Unexpected output path")
                data = src.read_bytes()
                graph = entry["prompt"][2]
                return {
                    "state": "success",
                    "prompt_id": task_id,
                    "file": filename,
                    "seed": graph["8"]["inputs"]["noise_seed"],
                    "prompt_sha256": hashlib.sha256(
                        graph["7"]["inputs"]["prompt"].encode()
                    ).hexdigest(),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "bytes": len(data),
                    "events_ms": times,
                    "run_ms": times["execution_success"] - times["execution_start"],
                    "workflow": graph,
                }, data
    raise RuntimeError("No matching MP4 in history")


if __name__ == "__main__":
    result, mp4 = collect(int(sys.argv[1]), sys.argv[2], sys.argv[3])
    print(json.dumps(result, ensure_ascii=False), flush=True)
    sys.stdout.buffer.write(mp4)

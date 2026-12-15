"""One-shot remote helper for the existing MiniMax H3 deployment.

This file is streamed to the trusted ModelArts host by ``h3_run.py``.  It does
not contain host names or credentials and it never starts or restarts a
service.  ``preflight`` is read-only.  ``submit`` performs exactly one POST
after taking the deployment submission lock and confirming an idle worker.
"""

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


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def request_tools():
    from submit_video import request_json, select_worker

    return request_json, select_worker


def verified_asset(item: dict) -> bytes:
    try:
        data = base64.b64decode(item["base64"], validate=True)
    except (KeyError, TypeError, ValueError, binascii.Error) as error:
        raise ValueError("Invalid source encoding") from error
    name = item.get("name")
    if not isinstance(name, str) or not name or Path(name).name != name:
        raise ValueError("Source name must be a basename")
    if not data or digest(data) != item.get("sha256"):
        raise ValueError("Source hash mismatch")
    return data


def preflight() -> None:
    request_json, _ = request_tools()
    instances_file = ROOT / "instances.json"
    instances = json.loads(instances_file.read_text())
    required = {
        "anchors_unet": "minimax_h3_fl2va_int8_convrot.safetensors",
        "anchors_lora": "minimax_h3_fl2v_turbo_4step_v1.1_768p_comfyui_bf16.safetensors",
        "reference_unet": "minimax_h3_ref2va_pruned_int8_convrot.safetensors",
        "reference_lora": "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors",
        "clip": "qwen3vl_32b_minimax_h3_int8_convrot.safetensors",
        "video_vae": "minimax_h3_video_vae_int8_convrot.safetensors",
        "audio_vae": "minimax_h3_audio_vae_fp32.safetensors",
    }
    workers = []
    worker_ports = []
    for item in instances:
        error = None
        queue = None
        try:
            queue = request_json(item["port"], "/queue")
        except Exception as exception:  # preserve all workers in the receipt
            error = type(exception).__name__ + ": " + str(exception)[:240]
        queued = None if queue is None else sum(len(value) for value in queue.values())
        workers.append(
            {
                "worker": item.get("id"),
                "device_count": len(item.get("devices", [])),
                "reachable": error is None,
                "queued_items": queued,
                "idle": queued == 0,
                "error": error,
            }
        )
        if error is None:
            worker_ports.append(item["port"])
    available = set()
    discovery_error = None
    if worker_ports:
        try:
            port = worker_ports[0]
            node_inputs = {
                "UNETLoader": "unet_name",
                "LoraLoaderModelOnly": "lora_name",
                "CLIPLoader": "clip_name",
                "VAELoader": "vae_name",
            }
            for node, key in node_inputs.items():
                result = request_json(port, "/object_info/" + node)
                descriptor = result[node]["input"]["required"][key]
                values = descriptor[0]
                if isinstance(values, list):
                    available.update(str(value) for value in values)
        except Exception as exception:
            discovery_error = type(exception).__name__ + ": " + str(exception)[:240]
    result = {
        "deployment": "existing-minimax-h3",
        "instances_file": instances_file.is_file(),
        "bridge": (ROOT / "h3_bridge").is_dir(),
        "weights": {name: filename in available for name, filename in required.items()},
        "weight_discovery_error": discovery_error,
        "workers": workers,
        "ready": (
            all(filename in available for filename in required.values())
            and any(row["idle"] and row["device_count"] >= 2 for row in workers)
        ),
        "checked_ms": int(time.time() * 1000),
        "new_jobs": 0,
    }
    print(json.dumps(result, ensure_ascii=False))


def submit() -> None:
    import bridge

    request_json, select_worker = request_tools()
    request = json.load(sys.stdin)
    text = request["text"]
    seed = int(request["seed"])
    mode = request["mode"]
    items = request["assets"]
    if mode not in {"anchors", "reference"}:
        raise ValueError("Unknown conditioning mode")
    expected = 2 if mode == "anchors" else 1
    if not isinstance(items, list) or len(items) != expected:
        raise ValueError(f"{mode} mode requires {expected} source asset(s)")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Prompt is empty")
    if not 0 <= seed < 2**64:
        raise ValueError("Seed is outside the unsigned 64-bit range")
    for item in items:
        verified_asset(item)
    content = [{"type": "text", "text": text}]
    sources = []
    if mode == "reference":
        item = items[0]
        content.append(
            {
                "type": "video_url",
                "role": "reference_video",
                "video_url": {"url": "data:video/mp4;base64," + item["base64"]},
            }
        )
        sources.append(
            {"role": "reference_video", "name": item["name"], "sha256": item["sha256"]}
        )
    else:
        for role, item in zip(("first_frame", "last_frame"), items):
            content.append(
                {
                    "type": "image_url",
                    "role": role,
                    "image_url": {"url": "data:image/png;base64," + item["base64"]},
                }
            )
            sources.append({"role": role, "name": item["name"], "sha256": item["sha256"]})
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
            "steps": 4,
            "seed": str(seed),
        },
    }
    spec = bridge.validate(body)
    # The conditioning bridge validates ``scope`` as an exact UUID hex value,
    # while the workflow tag may carry a human-readable experiment prefix.
    scope = uuid.uuid4().hex
    tag = "harbor_" + mode + "_" + scope
    with (ROOT / "runtime/submit.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        worker = select_worker(json.loads((ROOT / "instances.json").read_text()))
        port = worker["port"]
        if any(request_json(port, "/queue").values()):
            raise RuntimeError("No idle worker. No POST sent.")
        worker_input = ROOT / "instances" / ("worker-" + str(worker["id"])) / "input"
        with tempfile.TemporaryDirectory() as temporary:
            staged = bridge.stage_assets(spec["assets"], Path(temporary))
            spec["assets"] = bridge.prepare_assets(
                staged, Path(temporary), worker_input, scope
            )
        graph = bridge.make_workflow(spec, tag)
        graph["prompt"]["5"]["inputs"]["npu_count"] = str(len(worker["devices"]))
        event = {
            "worker": worker["id"],
            "port": port,
            "mode": mode,
            "seed": seed,
            "steps": 4,
            "filename_prefix": "h3_" + tag,
            "submitted_ms": int(time.time() * 1000),
            "prompt_sha256": digest(text.encode()),
            "source_assets": sources,
        }
        print(json.dumps({"intent": event, "spec": spec}, ensure_ascii=False), flush=True)
        reply = request_json(port, "/prompt", graph)
        event["prompt_id"] = reply["prompt_id"]
        print(json.dumps(event, ensure_ascii=False), flush=True)
        with (ROOT / "runtime/submissions.jsonl").open("a") as record:
            print(
                json.dumps(
                    dict(
                        event,
                        devices=worker["devices"],
                        output_directory=worker["output_directory"],
                    ),
                    ensure_ascii=False,
                ),
                file=record,
            )


def collect(port: int, task_id: str, prefix: str) -> None:
    request_json, _ = request_tools()
    worker = next(
        item
        for item in json.loads((ROOT / "instances.json").read_text())
        if item["port"] == port
    )
    entry = request_json(port, "/history/" + str(uuid.UUID(task_id))).get(task_id)
    if not entry:
        queue = request_json(port, "/queue")
        state = next(
            (name for name, value in queue.items() if any(row[1] == task_id for row in value)),
            "unknown",
        )
        print(json.dumps({"state": state}, ensure_ascii=False))
        return
    status = entry["status"]
    events = status["messages"]
    times = {name: value["timestamp"] for name, value in events if "timestamp" in value}
    if status["status_str"] != "success" or not status["completed"]:
        error = next(
            (value.get("exception_message", "") for name, value in events if name == "execution_error"),
            "",
        )
        print(
            json.dumps(
                {"state": status["status_str"], "message": error[:500], "events_ms": times},
                ensure_ascii=False,
            )
        )
        return
    base = Path(worker["output_directory"]).resolve()
    for node in entry["outputs"].values():
        for group in node.values():
            if not isinstance(group, list):
                continue
            for item in group:
                if not isinstance(item, dict):
                    continue
                filename = item.get("filename", "")
                if item.get("type") != "output" or not (
                    filename.startswith(prefix + "_") and filename.endswith(".mp4")
                ):
                    continue
                source = (base / item.get("subfolder", "") / filename).resolve()
                if not source.is_relative_to(base):
                    raise RuntimeError("Unexpected output path")
                data = source.read_bytes()
                graph = entry["prompt"][2]
                prompt = graph["7"]["inputs"]["prompt"]
                meta = {
                    "state": "success",
                    "prompt_id": task_id,
                    "file": filename,
                    "seed": graph["8"]["inputs"]["noise_seed"],
                    "prompt_sha256": digest(prompt.encode()),
                    "sha256": digest(data),
                    "bytes": len(data),
                    "events_ms": times,
                    "run_ms": times["execution_success"] - times["execution_start"],
                    "workflow": graph,
                }
                print(json.dumps(meta, ensure_ascii=False), flush=True)
                sys.stdout.buffer.write(data)
                return
    raise RuntimeError("No matching MP4 in history")


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: h3_remote.py preflight|submit|collect")
    action = sys.argv[1]
    if action == "preflight":
        preflight()
    elif action == "submit":
        submit()
    elif action == "collect" and len(sys.argv) == 5:
        collect(int(sys.argv[2]), sys.argv[3], sys.argv[4])
    else:
        raise SystemExit("Invalid remote action")


if __name__ == "__main__":
    main()

"""Atlas adapter for this shot. Offline by default. Keep all provider responses in .runtime."""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

import jsonschema

HERE = Path(__file__).resolve().parent
RUNTIME = HERE.parents[1] / ".runtime"
CLI = RUNTIME / "atlas-cli"
GEOM = RUNTIME / "atlas-depth"
RUN = RUNTIME / "atlas-jobs"
PROMPT = (HERE / "street.txt").read_text().strip()
TASKS = {
    "chisel": ("atlasChisel", "atlas-chisel"),
    "splat": ("posedImages2Splats", "posed-images2-splats"),
    "path": ("atlasGenerate", "atlas-generate"),
}


def check(stage, body):
    task, slug = TASKS[stage]
    spec = CLI / (slug + "-spec.md")
    if not spec.exists():
        url = "https://docs.atlas.worldlabs.ai/api-reference/" + slug + ".md"
        spec.write_bytes(urllib.request.urlopen(url, timeout=35).read())
    raw = spec.read_text()
    doc = json.JSONDecoder().raw_decode(raw[raw.index('{\n  "openapi"') :])[0]
    request = doc["paths"]["/api/v2/tasks:" + task]["post"]["requestBody"]
    schema = request["content"]["application/json"]["schema"]
    jsonschema.Draft202012Validator(
        dict(schema, components=doc["components"])
    ).validate(body)
    return hashlib.sha256(raw.encode()).hexdigest()


def followup(stage, frames, cameras):
    if len(frames) != 24:
        raise ValueError("Review all 24 views before continuing")
    refs = []
    for f in frames:
        refs.append(
            {
                "camera": f["camera"],
                "imageAsset": {"assetId": f["imageAsset"]["assetId"]},
                "depth": {
                    "depthAsset": {"assetId": f["depth"]["depthAsset"]["assetId"]}
                },
            }
        )
    if stage == "splat":
        return {"posedFrames": refs, "prompt": PROMPT, "enhancePrompt": False}
    return {
        "contextFrames": refs,
        "targetCameras": cameras,
        "returnDepth": False,
        "prompt": PROMPT,
        "enhancePrompt": False,
        "modelParameters": {"seed": 457864},
    }


def cli(*args):
    exe = CLI / "node_modules/.bin/worldlabs"
    # Recover reads only. Never issue a new generation to recover a failed poll.
    tries = 5 if args[0] in ("operations", "auth") else 1
    for attempt in range(tries):
        proc = subprocess.run(
            [exe, *args, "--json"], capture_output=True, text=True, check=False
        )
        if not proc.returncode or "fetch failed" not in proc.stderr:
            break
        if attempt + 1 < tries:
            time.sleep(2**attempt)
    if proc.returncode:
        # Do not forward secrets or provider asset URLs to public logs.
        (RUN / "cli-error.txt").write_text(proc.stderr)
        raise RuntimeError(
            "Check local CLI error. Do not resubmit an unresolved operation."
        )
    return json.loads(proc.stdout)


def save(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False))
    temp.replace(path)


def run(stage, request, usd, variant=""):
    tag = variant + stage
    cli("auth", "status")
    key = "switchyard-" + hashlib.sha256(request.read_bytes()).hexdigest()
    record = RUN / (tag + ".receipt.json")
    if record.exists():
        current = json.loads(record.read_text())
        if current["key"] != key or not current.get("operation"):
            raise RuntimeError(
                "Check previous request and reconcile its operation first"
            )
    else:
        previous = sum(
            json.loads(p.read_text())["usd_ceiling"] for p in RUN.glob("*.receipt.json")
        )
        if usd is None or not 0 < usd <= 50 - previous:
            raise ValueError(
                "Supply a verified USD upper estimate within the remaining budget"
            )
        current = {"key": key, "usd_ceiling": usd}
        with record.open("x") as f:
            json.dump(current, f)
        job = cli(
            "tasks",
            "run",
            TASKS[stage][0],
            "--request",
            str(request),
            "--idempotency-key",
            key,
        )
        current["operation"] = job["id"]
        save(record, current)
    op = current["operation"]
    print(stage, op, flush=True)
    job = cli("operations", "wait", op, "--timeout", "2400")
    if job.get("error") or not job.get("done"):
        save(RUN / (tag + ".failure.json"), job)
        raise RuntimeError("No successful output. Inspect existing operation.")
    save(RUN / (tag + ".result.json"), job["response"])
    if stage == "path":
        from retrieve import fetch

        fetch(tag)
        return
    dst = RUN / tag
    if not (dst / "operation.json").exists():
        cli("operations", "download", op, "--out", str(dst), "--timeout", "1200")


def upload_inputs(body):
    from concurrent.futures import ThreadPoolExecutor

    cache = RUN / "uploads"
    cache.mkdir(exist_ok=True)

    def upload(frame):
        ref = frame["depth"]["logDepthAsset"]
        blob = base64.b64decode(ref["base64"])
        name = hashlib.sha256(blob).hexdigest()
        path = cache / (name + ".png")
        receipt = path.with_suffix(".json")
        if not receipt.exists():
            path.write_bytes(blob)
            result = cli("assets", "upload", str(path))
            save(receipt, {"assetId": result["id"]})
        frame["depth"]["logDepthAsset"] = json.loads(receipt.read_text())

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(upload, body["targetFrames"]))


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "stage", choices=["verify", *TASKS], nargs="?", default="verify"
    )
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--usd-ceiling", type=float)
    parser.add_argument("--windows", action="store_true")
    parser.add_argument(
        "--witness", action="store_true", help="Sample six unseen camera poses"
    )
    flags = parser.parse_args()
    if flags.witness and (not flags.windows or flags.stage != "path"):
        parser.error("Use --witness for the selected windows path only")
    global PROMPT
    prefix = "windows-" if flags.windows else ""
    if flags.windows:
        PROMPT = (HERE / "windows.txt").read_text().strip()
    CLI.mkdir(parents=True, exist_ok=True)
    RUN.mkdir(parents=True, exist_ok=True)
    first, cameras = prepare()
    seed_views = [
        {
            "camera": f["camera"],
            "imageAsset": {"assetId": "offline-image"},
            "depth": {"depthAsset": {"assetId": "offline-depth"}},
        }
        for f in first["targetFrames"]
    ]
    if flags.stage == "verify":
        if flags.submit:
            parser.error("Verification is offline")
        # Placeholders validate only the downstream request shapes; never submit these.
        checks = {
            s: check(s, first if s == "chisel" else followup(s, seed_views, cameras))
            for s in TASKS
        }
        print(
            json.dumps(
                {
                    "schema_sha256": checks,
                    "views": len(seed_views),
                    "poses": len(cameras),
                },
                indent=2,
            )
        )
        return
    body = first
    if flags.stage != "chisel":
        frames = json.loads((RUN / (prefix + "chisel.result.json")).read_text())[
            "frames"
        ]
        if flags.witness:
            prefix = "witness-"
            witness = json.loads((GEOM / "held-out-witness-cameras.json").read_text())[
                "frames"
            ]
            cameras = [witness[i]["camera"] for i in (0, 14, 28, 49, 72, 95)]
        body = followup(flags.stage, frames, cameras)
    check(flags.stage, body)
    if flags.submit and flags.stage == "chisel":
        audit = json.loads((HERE / "input-audit.json").read_text())["depth_checks"]
        if len(audit) != 24 or max(v["median_abs_height_m"] for v in audit) > 0.1:
            raise ValueError("Depth preflight failed")
        for view, report in zip(first["targetFrames"], audit, strict=True):
            data = base64.b64decode(view["depth"]["logDepthAsset"]["base64"])
            if hashlib.sha256(data).hexdigest() != report["sha256"]:
                raise ValueError("Depth changed since last review")
        upload_inputs(body)
        check(flags.stage, body)
    path = RUN / (
        prefix + flags.stage + (".request.json" if flags.submit else ".preview.json")
    )
    if flags.submit and (RUN / (prefix + flags.stage + ".receipt.json")).exists():
        if not path.exists() or json.loads(path.read_text()) != body:
            raise RuntimeError("Do not overwrite an existing operation's input")
    else:
        save(path, body)
    print("Prepared", flags.stage, path.stat().st_size, "bytes", flush=True)
    if flags.submit:
        run(flags.stage, path, flags.usd_ceiling, prefix)


def prepare():
    import math

    import cv2
    import numpy as np

    parts = json.loads((GEOM / "depth-manifest.json").read_text())["items"]
    poses = json.loads((GEOM / "cameras.json").read_text())["frames"]
    ids = list(range(1224, 1320))
    if [row["sourceFrame"] for row in poses] != ids or [
        row["sourceFrame"] for row in parts
    ] != ids:
        raise ValueError("Wrong camera time range or order")
    views, cameras = [], []
    for i, (row, pose) in enumerate(zip(parts, poses)):
        cam = pose["camera"]
        k, e = cam["intrinsics"], cam["extrinsics"]
        if not (
            k["width"] == 1280
            and k["height"] == 720
            and abs(k["cx"] - 640) < 1e-4
            and abs(k["cy"] - 360) < 1e-4
            and e["coordinateSystem"] == "rub"
            and abs(math.hypot(*e["quaternion"]) - 1) < 1e-5
            and abs(pose["second"] - ids[i] / 24) < 1e-5
            and row["cameraIndex"] == i
        ):
            raise ValueError(f"Invalid camera {i}")
        cameras.append(cam)
        if not row.get("depth"):
            continue
        path = (GEOM / row["depth"]).resolve()
        if not path.is_relative_to(GEOM.resolve() / "depth") or path.suffix != ".png":
            raise ValueError("Depth files must be inside the input directory")
        data = path.read_bytes()
        png = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
        if not (
            png.shape == (720, 1280)
            and png.dtype == np.uint16
            and 0 < row["zMin"] < row["zMax"]
            and png.max() > 0
            and len(data) < 10 * 1024 * 1024
        ):
            raise ValueError(f"Invalid depth {i}")
        depth = {
            "logDepthAsset": {"base64": base64.b64encode(data).decode("ascii")},
            "zMin": row["zMin"],
            "zMax": row["zMax"],
        }
        views.append({"camera": cam, "depth": depth})
    if (
        len(views) != 24
        or views[0]["camera"] != cameras[0]
        or views[-1]["camera"] != cameras[-1]
    ):
        raise ValueError("Expected 24 depth views including both ends")
    body = {
        "targetFrames": views,
        "prompt": PROMPT,
        "enhancePrompt": False,
        "returnDepth": True,
        "voxelSize": 0,
        "modelParameters": {"seed": 457864},
    }
    return body, cameras


if __name__ == "__main__":
    main()

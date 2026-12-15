"""Submit and collect an H3 take from a first frame, anchor pair or previs video."""

import argparse
import base64
import hashlib
import json
import re
import runpy
import shlex
import subprocess
import time
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "research/2026-12-14-h3-vehicle-baseline"
HERE = Path(__file__).resolve().parent


def remote(script, *args, text=""):
    """Reuse the verified deployment route with host-key checks."""
    cmd = runpy.run_path(str(HERE.parent / "harbor-city" / "h3_run.py"))["ssh_base"]()
    if not cmd:
        raise RuntimeError("No configured H3 deployment route")
    cmd.append(
        "cd ~/work/minimax-h3-deployment && venv/bin/python -B - "
        + shlex.join(list(map(str, args)))
    )
    source = HERE / script if script == "submit.py" else BASE / script
    code = source.read_text()
    if text:
        code = "import io,sys; sys.stdin=io.StringIO(" + repr(text) + ")\n" + code
    return cmd, code.encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(path, kind):
    data = path.read_bytes()
    limit = 64 * 1024 * 1024 if kind == "video" else 8 * 1024 * 1024
    if not data or len(data) > limit:
        raise ValueError(
            f"{path} is empty or exceeds the {limit // 1024 // 1024} MiB limit"
        )
    if kind == "frame" and (
        path.suffix.lower() != ".png" or not data.startswith(b"\x89PNG\r\n\x1a\n")
    ):
        raise ValueError(f"{path} must be a PNG image")
    if kind == "video" and path.suffix.lower() != ".mp4":
        raise ValueError(f"{path} must be an MP4 file")
    return {
        "name": path.name,
        "sha256": sha(data),
        "base64": base64.b64encode(data).decode("ascii"),
    }


def submit(args, log):
    if args.seed is None:
        raise ValueError("submit requires --seed")
    if args.video and args.steps != 4:
        raise ValueError("reference-video mode requires --steps 4")
    text = (args.folder / "prompts" / (args.name + ".txt")).read_text().strip()
    payload = {
        "text": text,
        "seed": args.seed,
        "steps": args.steps,
        "frames": [encoded(path.resolve(), "frame") for path in (args.frames or [])],
        "video": encoded(args.video.resolve(), "video") if args.video else None,
    }
    cmd, code = remote(
        "submit.py",
        text=json.dumps(payload, ensure_ascii=False),
    )
    with log.open("xb") as stream:
        subprocess.run(cmd, input=code, stdout=stream, check=True, timeout=120)
    lines = log.read_text().splitlines()
    if len(lines) != 2:
        raise RuntimeError(
            "Submission receipt is incomplete. Inspect the original task before retrying."
        )
    intent, job = map(json.loads, lines)
    if job["prompt_sha256"] != sha(text.encode()) or job["seed"] != args.seed:
        raise RuntimeError("Submission receipt does not match the local request")
    if intent["intent"]["source_assets"] != job["source_assets"]:
        raise RuntimeError("Source asset receipt mismatch")
    print(args.name, job["prompt_id"], flush=True)


def collect(args, log, receipt, output):
    lines = log.read_text().splitlines()
    if len(lines) != 2:
        raise RuntimeError(
            "Missing task ID. Inspect the submission log before retrying."
        )
    intent, job = map(json.loads, lines)
    if job["prompt_sha256"] != sha(intent["spec"]["prompt"].encode()):
        raise ValueError("Prompt hash mismatch")
    if receipt.exists() and output.exists():
        saved = json.loads(receipt.read_text())
        if sha(output.read_bytes()) == saved["sha256"]:
            return
    cmd, code = remote(
        "collect.py", job["port"], job["prompt_id"], job["filename_prefix"]
    )
    attempts = 38 if args.action == "watch" else 1
    # A dropped read must never be treated as a failed generation or a reason
    # to submit again. Only watch retries, always with the original task ID.
    failures = 0
    for _ in range(attempts):
        try:
            raw = subprocess.check_output(cmd, input=code, timeout=90)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            if isinstance(exc, subprocess.CalledProcessError) and exc.returncode != 255:
                raise RuntimeError("Collector failed. Inspect the saved task ID.") from None
            failures += 1
            if args.action != "watch" or failures > 2:
                raise RuntimeError("Read interrupted. Resume watch with the saved ID.") from None
            time.sleep(8 * failures)
            continue
        failures = 0
        head, _, media = raw.partition(b"\n")
        meta = json.loads(head)
        print(args.name, meta["state"], meta.get("run_ms", ""), flush=True)
        if meta["state"] == "error":
            receipt.write_bytes(head + b"\n")
            raise RuntimeError("Execution failed. Check the saved receipt.")
        if meta["state"] == "success":
            if (
                not media
                or len(media) != meta["bytes"]
                or sha(media) != meta["sha256"]
                or any(
                    job[key] != meta[key]
                    for key in ("prompt_id", "seed", "prompt_sha256")
                )
            ):
                raise RuntimeError("Returned media or task receipt does not match")
            if output.exists() and output.read_bytes() != media:
                raise FileExistsError("A different local MP4 already exists")
            output.write_bytes(media)
            receipt.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
            return
        if args.action == "collect":
            return
        time.sleep(16)
    raise TimeoutError("No result yet. Continue watching the existing task ID.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("submit", "collect", "watch"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("name")
    parser.add_argument("--seed", type=int)
    condition = parser.add_mutually_exclusive_group()
    condition.add_argument("--video", type=Path)
    condition.add_argument("--frames", type=Path, nargs=2)
    parser.add_argument("--steps", type=int, choices=(4, 8), default=4)
    condition.add_argument("--first", type=Path)
    args = parser.parse_args()
    if args.first:
        args.frames = [args.first]
    if not re.fullmatch(r"[a-z][a-z0-9-]*", args.name):
        parser.error("name must use lower-case letters, digits and hyphens")
    if args.action == "submit" and not (args.video or args.frames):
        parser.error("submit requires --video, --first or --frames")
    if args.action != "submit" and (
        args.video or args.frames or args.seed is not None or args.steps != 4
    ):
        parser.error("conditioning and seed options are only valid for submit")
    for directory in ("logs", "outputs", "shots", "prompts"):
        (args.folder / directory).mkdir(exist_ok=True, parents=True)
    stem = args.folder / "logs" / args.name
    log = stem.with_suffix(".jsonl")
    receipt = stem.with_suffix(".json")
    output = args.folder / "outputs" / (args.name + ".mp4")
    if args.action == "submit":
        submit(args, log)
    else:
        collect(args, log, receipt, output)


if __name__ == "__main__":
    main()

"""Execute one named H3 take in an experiment folder using R01's verified remote bridge."""

import argparse
import base64
import hashlib
import json
import re
import runpy
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "research/2026-12-14-h3-vehicle-baseline"
remote = runpy.run_path(str(BASE / "run.py"))["remote"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["submit", "collect", "watch"])
    p.add_argument("folder", type=Path)
    p.add_argument("name")
    p.add_argument("--seed", type=int, default=26121403)
    p.add_argument("--frames", type=Path, nargs=2)
    a = p.parse_args()
    if not re.fullmatch("[a-z][a-z0-9-]*", a.name):
        sys.exit("Unsafe name")
    for d in ("logs", "outputs", "shots", "prompts"):
        (a.folder / d).mkdir(exist_ok=True, parents=True)
    prefix = a.folder / "logs" / a.name
    log = prefix.with_suffix(".jsonl")
    receipt = prefix.with_suffix(".json")
    output = a.folder / "outputs" / (a.name + ".mp4")
    if a.action == "submit":
        text = (a.folder / "prompts" / (a.name + ".txt")).read_text().strip()
        images = [
            base64.b64encode(x.read_bytes()).decode("ascii") for x in (a.frames or [])
        ]
        cmd, code = remote(
            "submit.py",
            a.seed,
            text=json.dumps({"text": text, "frames": images}, ensure_ascii=False),
        )
        with log.open("xb") as stream:
            subprocess.run(cmd, input=code, stdout=stream, check=True, timeout=100)
        print(
            a.name,
            json.loads(log.read_text().splitlines()[-1])["prompt_id"],
            flush=True,
        )
        return
    intent, job = map(json.loads, log.read_text().splitlines())
    if job["prompt_sha256"] != sha(intent["spec"]["prompt"].encode()):
        raise ValueError("Wrong prompt hash")
    if (
        receipt.exists()
        and output.exists()
        and sha(output.read_bytes()) == json.loads(receipt.read_text())["sha256"]
    ):
        return
    cmd, code = remote(
        "collect.py", job["port"], job["prompt_id"], job["filename_prefix"]
    )
    for n in range(38 if a.action == "watch" else 1):
        raw = subprocess.check_output(cmd, input=code, timeout=90)
        head, _, media = raw.partition(b"\n")
        meta = json.loads(head)
        print(a.name, meta["state"], meta.get("run_ms", ""), flush=True)
        if meta["state"] == "error":
            receipt.write_bytes(head + b"\n")
            sys.exit("Execution failed. Check receipt.")
        if meta["state"] == "success":
            if (
                not media
                or len(media) != meta["bytes"]
                or sha(media) != meta["sha256"]
                or any(
                    job[k] != meta[k] for k in ("prompt_id", "seed", "prompt_sha256")
                )
            ):
                sys.exit("Wrong media or task")
            if output.exists() and output.read_bytes() != media:
                sys.exit("Existing media differs")
            output.write_bytes(media)
            receipt.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
            return
        if a.action == "collect":
            return
        time.sleep(16)
    sys.exit("No result yet. Use collect on the existing ID.")


if __name__ == "__main__":
    main()

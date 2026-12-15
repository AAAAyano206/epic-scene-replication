"""Local SSH driver. No service restarts, no automatic POST retry. Use a trusted SSH alias."""

import argparse
import base64
import hashlib
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def remote(script, *args, text=""):
    host = os.environ["H3_MODELARTS_HOST"]
    if host.startswith("-") or any(x.isspace() for x in host):
        raise ValueError("Invalid SSH destination")
    cmd = [
        "ssh",
        "-T",
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "ConnectTimeout=10",
    ]
    if "H3_MODELARTS_KEY" in os.environ:
        cmd.extend(
            [
                "-o",
                "IdentitiesOnly=yes",
                "-i",
                os.path.expanduser(os.environ["H3_MODELARTS_KEY"]),
            ]
        )
    if "H3_MODELARTS_PORT" in os.environ:
        cmd.extend(["-p", str(int(os.environ["H3_MODELARTS_PORT"]))])
    cmd.extend(
        [
            host,
            "cd ~/work/minimax-h3-deployment && venv/bin/python -B - "
            + shlex.join(list(map(str, args))),
        ]
    )
    code = (HERE / script).read_text()
    if text:
        code = "import io,sys; sys.stdin=io.StringIO(" + repr(text) + ")\n" + code
    return cmd, code.encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["submit", "collect"])
    parser.add_argument("seed", type=int)
    parser.add_argument("--group", choices=["a", "b", "c"], default="a")
    parser.add_argument("--prompt", type=Path, default=None)
    args = parser.parse_args()
    seed = args.seed
    name = str(seed) if args.group == "a" else f"{args.group}-{seed}"
    log = HERE / "logs" / f"{name}.jsonl"
    out = HERE / "outputs" / f"{name}.mp4"
    receipt = HERE / "logs" / f"{name}.json"
    log.parent.mkdir(exist_ok=True)
    out.parent.mkdir(exist_ok=True)
    if args.action == "submit":
        prompt = args.prompt or HERE / "prompts" / (
            "golden-pass.txt" if args.group == "a" else "hold-three.txt"
        )
        payload = {"text": prompt.read_text().strip(), "frames": []}
        for index in {"a": [], "b": [0], "c": [0, 99]}[args.group]:
            png = (HERE / "outputs" / f"f-{index}.png").read_bytes()
            payload["frames"].append(base64.b64encode(png).decode("ascii"))
        cmd, code = remote(
            "submit.py", seed, text=json.dumps(payload, ensure_ascii=False)
        )
        with log.open("xb") as stream:
            subprocess.run(cmd, input=code, stdout=stream, check=True, timeout=80)
        print(json.loads(log.read_text().splitlines()[-1])["prompt_id"])
        return
    lines = log.read_text().splitlines()
    if len(lines) != 2:
        sys.exit(
            "Missing submission receipt. Check the original task before trying again."
        )
    job = json.loads(lines[-1])
    if seed != job["seed"]:
        sys.exit("Seed mismatch")
    cmd, code = remote(
        "collect.py", job["port"], job["prompt_id"], job["filename_prefix"]
    )
    head, _sep, media = subprocess.check_output(cmd, input=code, timeout=90).partition(
        b"\n"
    )
    meta = json.loads(head)
    print(name, meta["state"], meta.get("run_ms", ""), meta.get("message", ""))
    if meta["state"] != "success":
        if meta["state"] == "error":
            receipt.write_bytes(head + b"\n")
        return
    if (
        not media
        or len(media) != meta["bytes"]
        or hashlib.sha256(media).hexdigest() != meta["sha256"]
        or any(job[k] != meta[k] for k in ["seed", "prompt_id", "prompt_sha256"])
    ):
        sys.exit("Media or receipt verification failed")
    if out.exists() and out.read_bytes() != media:
        sys.exit("Different local MP4 already exists")
    out.write_bytes(media)
    receipt.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()

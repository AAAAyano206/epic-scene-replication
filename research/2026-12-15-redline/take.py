"""Submit an original keyframe to one idle H3 worker. Never retry an ambiguous POST."""

from pathlib import Path
import argparse, base64, json, hashlib, subprocess, runpy, sys, time, shlex

here = Path(__file__).resolve().parent
root = here.parents[1]
original = root / "research/2026-12-14-h3-vehicle-baseline"
kw = runpy.run_path(str(root / "skills/harbor-city/h3_run.py"))
kw["remote_preflight"].__globals__["LOGS"] = here / "logs"


def remote(script, args, payload=None):
    base = kw["ssh_base"]()
    assert base
    code = (original / script).read_text()
    if script == "submit.py":
        assert code.count('"steps": 8') == 1
        code = code.replace('"steps": 8', '"steps": 4')
    if payload is not None:
        code = (
            "import io,sys; sys.stdin=io.StringIO("
            + repr(json.dumps(payload, ensure_ascii=False))
            + ")\n"
            + code
        )
    cmd = [
        *base,
        "cd ~/work/minimax-h3-deployment && venv/bin/python -B - " + shlex.join(list(map(str, args))),
    ]
    return cmd, code.encode()


def sha(d):
    return hashlib.sha256(d).hexdigest()


def take(a):
    name = a.name
    assert name.replace("-", "").isalnum()
    log = here / "logs" / (name + ".jsonl")
    receipt = log.with_suffix(".json")
    movie = here / "outputs/takes" / (name + ".mp4")
    if a.mode == "submit":
        assert not log.exists() and not movie.exists()
        prompt = (here / "prompts" / (name + ".txt")).read_text().strip()
        inputs = [Path(s) for s in a.images]
        assert 0 < len(inputs) <= 2
        files = [i.read_bytes() for i in inputs]
        if len(files) == 1 and inputs[0].suffix == ".mp4":
            kw["validate_source_video"](inputs[0])
            asset = {
                "base64": base64.b64encode(files[0]).decode(),
                "sha256": sha(files[0]),
                "name": inputs[0].name,
            }
            req = {"text": prompt, "assets": [asset], "seed": a.seed, "mode": "reference"}
            cmd, code = remote(root / "skills/harbor-city/h3_remote.py", ["submit"], req)
        else:
            assert all(d.startswith(b"\x89PNG") for d in files)
            req = {"text": prompt, "frames": [base64.b64encode(i).decode() for i in files]}
            cmd, code = remote("submit.py", [a.seed], req)
        meta = {
            "name": name,
            "seed": a.seed,
            "input": [
                {"path": str(x.resolve().relative_to(root)), "sha256": sha(raw)}
                for x, raw in zip(inputs, files)
            ],
            "prompt": prompt,
        }
        (here / "logs" / (name + "-input.json")).write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n"
        )
        with log.open("xb") as f:
            result = subprocess.run(cmd, input=code, stdout=f, stderr=subprocess.PIPE, timeout=125)
        if result.returncode:
            print(
                "submit failed",
                name,
                result.stderr.decode(errors="replace").splitlines()[-1][:115],
                "check intent first",
                flush=True,
            )
            sys.exit(2)
        print("submitted", name, flush=True)
    events = [json.loads(s) for s in log.read_text().splitlines()]
    assert len(events) == 2
    intent, job = events
    assert sha(intent["spec"]["prompt"].encode()) == job["prompt_sha256"]
    if movie.exists() and receipt.exists():
        assert sha(movie.read_bytes()) == json.loads(receipt.read_text())["sha256"]
        return
    cmd, code = remote("collect.py", [job["port"], job["prompt_id"], job["filename_prefix"]])
    for k in range(1 if a.mode == "check" else 65):
        if a.mode == "submit" and not k:
            time.sleep(25)
        r = subprocess.run(cmd, input=code, capture_output=True, timeout=110)
        if r.returncode:
            time.sleep(8)
            continue
        head, _, data = r.stdout.partition(b"\n")
        meta = json.loads(head)
        if meta["state"] == "success":
            assert (
                sha(data) == meta["sha256"]
                and len(data) == meta["bytes"]
                and all(meta[h] == job[h] for h in ["prompt_id", "seed", "prompt_sha256"])
            )
            movie.write_bytes(data)
            receipt.write_bytes(head + b"\n")
            print("received", name, len(data), meta["run_ms"], flush=True)
            subprocess.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-threads",
                    "2",
                    "-i",
                    str(movie),
                    "-vf",
                    "select=not(mod(n\\,12)),scale=292:-2,tile=4x3",
                    "-frames:v",
                    "1",
                    "-y",
                    str(here / "shots" / (name + ".jpg")),
                ],
                check=True,
            )
            return
        print(name, meta["state"], flush=True)
        if meta["state"] == "error":
            receipt.write_bytes(head)
            sys.exit(3)
        if a.mode == "check":
            return
        time.sleep(15)
    sys.exit(4)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["submit", "watch", "check", "preflight"])
    p.add_argument("name", nargs="?")
    p.add_argument("seed", type=int, nargs="?")
    p.add_argument("images", nargs="*")
    a = p.parse_args()
    if a.mode == "preflight":
        r = kw["remote_preflight"]()
        print("ready", r["ready"])
        sys.exit(0 if r["ready"] else 1)
    take(a)

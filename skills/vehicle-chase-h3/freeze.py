"""Save the transfer trial's exact scenario substitution, code hashes and seed order."""

import argparse
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

tool = Path(__file__).resolve().parent
repo = tool.parents[1]
bridge = repo / "research/2026-12-14-h3-vehicle-baseline"
detector = tool.parent / "_shared/vehicle-visibility"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--create", action="store_true")
    ap.add_argument("--seeds", type=int, nargs="+")
    ap.add_argument(
        "--template", choices=["wide", "front", "endpoints"], default="front"
    )
    a = ap.parse_args()
    folder = a.folder.resolve()
    log = folder / "logs"
    log.mkdir(exist_ok=True, parents=True)
    dest = log / "frozen.json"
    if a.create:
        if not a.seeds or len(a.seeds) != len(set(a.seeds)) or any(log.glob("*.jsonl")):
            ap.error("Provide distinct ordered seeds before submitting any jobs")
        freeze = {
            "at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
            "template": a.template,
            "seeds": a.seeds,
        }
    else:
        freeze = json.loads(dest.read_text())
    body = (tool / (freeze["template"] + ".txt")).read_text()
    scenes = json.loads((tool / "scenes.json").read_text())
    expected = {
        scene: digest(body.replace("{{setting}}", scenes[scene]).strip().encode())
        for scene in ["city", "bend", "night"]
    }
    files = [
        folder / "plan.md",
        *tool.glob("*.py"),
        *tool.glob("*.txt"),
        tool / "scenes.json",
        detector / "check_visibility.py",
        *(bridge / n for n in ["run.py", "submit.py", "collect.py"]),
    ]
    hashes = {str(f.relative_to(repo)): digest(f.read_bytes()) for f in sorted(files)}
    if a.create:
        with dest.open("x") as stream:
            json.dump(
                {**freeze, "sha256": hashes, "prompt_sha256": expected},
                stream,
                indent=2,
            )
            stream.write("\n")
        return
    if hashes != freeze["sha256"] or expected != freeze["prompt_sha256"]:
        ap.error("Code, plan or prompt changed after freezing")
    reports = {}
    for job in log.glob("*.jsonl"):
        intent, event = map(json.loads, job.read_text().splitlines())
        scene = job.stem.split("-")[0]
        if event["prompt_sha256"] != expected[scene] or intent["spec"]["assets"]:
            ap.error("Only the scene variable may change")
        reports.setdefault(scene, []).append((event["submitted_ms"], event["seed"]))
    for scene, jobs in reports.items():
        if [j[1] for j in sorted(jobs)] != freeze["seeds"][: len(jobs)]:
            ap.error("Out of order seeds in " + scene)
    print("Verified", freeze["at"], {k: len(v) for k, v in reports.items()})


if __name__ == "__main__":
    main()

"""Audit saved H3 evidence without network or new generation."""

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path


def check(ok, error):
    if not ok:
        raise ValueError(error)


def stamp(ms):
    return datetime.fromtimestamp(ms / 1000, timezone(timedelta(hours=8))).isoformat(
        timespec="milliseconds"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    a = p.parse_args()
    d = a.folder
    jobs = []
    for log in sorted((d / "logs").glob("*.jsonl")):
        name = log.stem
        intent, job = map(json.loads, log.read_text().splitlines())
        receipt = json.loads(log.with_suffix(".json").read_text())
        spec = intent["spec"]
        review = json.loads((log.parent / (name + "-review.json")).read_text())
        text = (d / "prompts" / (name + ".txt")).read_text().strip()
        check(
            hashlib.sha256(text.encode()).hexdigest()
            == job["prompt_sha256"]
            == receipt["prompt_sha256"],
            name + " prompt hash mismatch",
        )
        graph = receipt["workflow"]
        check(
            text == spec["prompt"] == graph["7"]["inputs"]["prompt"],
            name + " prompt changed",
        )
        check(job["prompt_id"] == receipt["prompt_id"], name + " job mismatch")
        check(
            job["seed"] == spec["seed"] == graph["8"]["inputs"]["noise_seed"],
            name + " seed mismatch",
        )
        check(
            spec["steps"] == graph["10"]["inputs"]["steps"] == 8
            and spec["duration"] == 6
            and spec["fps"] == 24,
            name + " settings mismatch",
        )
        for asset in spec["assets"]:
            node = graph["7"]["inputs"][asset["role"]][0]
            check(
                graph[node]["inputs"]["image"] == asset["input_name"],
                name + " anchor mismatch",
            )
        for label, filename in [
            ("source", name + ".mp4"),
            ("display", review["video"]),
        ]:
            video = d / "outputs" / filename
            check(
                hashlib.sha256(video.read_bytes()).hexdigest()
                == review[label]["sha256"],
                filename + " local hash mismatch",
            )
            subprocess.run(["git", "check-ignore", "-q", str(video)], check=True)
        check(
            review["source"]["sha256"] == receipt["sha256"],
            name + " remote hash mismatch",
        )
        check(
            int(review["display"]["video"]["nb_frames"]) == 144,
            name + " frame count error",
        )
        check((d / "shots" / (name + ".jpg")).is_file(), name + " no contact sheet")
        jobs.append(
            {
                "name": name,
                "seed": job["seed"],
                "task": job["prompt_id"],
                "inputs": [a["sha256"] for a in spec["assets"]],
                "submitted": stamp(job["submitted_ms"]),
                "finished": stamp(receipt["events_ms"]["execution_success"]),
                "run_ms": receipt["run_ms"],
                "npu_count": int(graph["5"]["inputs"]["npu_count"]),
                "source_sha256": receipt["sha256"],
                "display": review["video"],
                "display_sha256": review["display"]["sha256"],
            }
        )
    check(jobs, "No submissions")
    total = {
        "requests": len(jobs),
        "requested_seconds": 6 * len(jobs),
        "workflow_s": sum(j["run_ms"] for j in jobs) / 1000,
        "npu_hours": round(
            sum(j["npu_count"] * j["run_ms"] for j in jobs) / 3600000, 6
        ),
    }
    print(total)
    (d / "logs" / "audit.json").write_text(
        json.dumps({**total, "jobs": jobs}, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()

"""Audit saved conditioned H3 evidence without network access or new generation."""

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(value, message):
    if not value:
        raise ValueError(message)


def stamp(milliseconds):
    zone = timezone(timedelta(hours=8))
    return datetime.fromtimestamp(milliseconds / 1000, zone).isoformat(
        timespec="milliseconds"
    )


def graph_input(graph, asset, video_index):
    if asset["kind"] == "video":
        components = graph["7"]["inputs"][f"ref_videos.ref_video_{video_index}"][0]
        loader = graph[components]["inputs"]["video"][0]
        return graph[loader]["inputs"]["file"]
    node = graph["7"]["inputs"][asset["role"]][0]
    return graph[node]["inputs"]["image"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    folder = args.folder
    jobs = []
    for log in sorted((folder / "logs").glob("*.jsonl")):
        name = log.stem
        lines = log.read_text().splitlines()
        check(len(lines) == 2, name + " submission log is incomplete")
        intent, job = map(json.loads, lines)
        receipt = json.loads(log.with_suffix(".json").read_text())
        review = json.loads((log.parent / (name + "-review.json")).read_text())
        spec = intent["spec"]
        event = intent["intent"]
        text = (folder / "prompts" / (name + ".txt")).read_text().strip()
        prompt_hash = digest(text.encode())
        check(
            prompt_hash == job["prompt_sha256"] == receipt["prompt_sha256"],
            name + " prompt hash mismatch",
        )
        graph = receipt["workflow"]
        check(
            text == spec["prompt"] == graph["7"]["inputs"]["prompt"],
            name + " prompt changed",
        )
        check(job["prompt_id"] == receipt["prompt_id"], name + " task ID mismatch")
        check(
            job["seed"] == spec["seed"] == graph["8"]["inputs"]["noise_seed"],
            name + " seed mismatch",
        )
        check(
            job["steps"] == spec["steps"] == graph["10"]["inputs"]["steps"],
            name + " step mismatch",
        )
        check(spec["duration"] == 6 and spec["fps"] == 24, name + " timing mismatch")
        check(
            event["source_assets"] == job["source_assets"],
            name + " local source metadata changed",
        )
        expected_mode = (
            "ref2va" if any(a["kind"] == "video" for a in spec["assets"]) else "fl2va"
        )
        check(spec["mode"] == expected_mode, name + " conditioning mode mismatch")
        check(
            len(spec["assets"]) == len(job["source_assets"]),
            name + " asset count mismatch",
        )
        processed = []
        video_index = 0
        for source, asset in zip(job["source_assets"], spec["assets"]):
            check(source["role"] == asset["role"], name + " asset role mismatch")
            check(
                graph_input(graph, asset, video_index) == asset["input_name"],
                name + " graph asset mismatch",
            )
            processed.append(
                {
                    "role": asset["role"],
                    "input_name": asset["input_name"],
                    "sha256": asset["sha256"],
                }
            )
            video_index += asset["kind"] == "video"
        source_video = folder / "outputs" / (name + ".mp4")
        display_video = folder / "outputs" / review["video"]
        for label, video in (("source", source_video), ("display", display_video)):
            check(
                digest(video.read_bytes()) == review[label]["sha256"],
                name + " " + label + " media mismatch",
            )
            subprocess.run(["git", "check-ignore", "-q", str(video)], check=True)
        check(
            review["source"]["sha256"] == receipt["sha256"],
            name + " remote media hash mismatch",
        )
        check(
            int(review["display"]["video"]["nb_frames"]) == 144,
            name + " display frame count mismatch",
        )
        check(
            (folder / "shots" / (name + ".jpg")).is_file(),
            name + " contact sheet missing",
        )
        jobs.append(
            {
                "name": name,
                "mode": spec["mode"],
                "seed": job["seed"],
                "steps": job["steps"],
                "task": job["prompt_id"],
                "local_inputs": job["source_assets"],
                "inputs": [item["sha256"] for item in processed],
                "processed_inputs": processed,
                "submitted": stamp(job["submitted_ms"]),
                "finished": stamp(receipt["events_ms"]["execution_success"]),
                "run_ms": receipt["run_ms"],
                "npu_count": int(graph["5"]["inputs"]["npu_count"]),
                "checkpoint": graph["1"]["inputs"]["unet_name"],
                "source_sha256": receipt["sha256"],
                "display": review["video"],
                "display_sha256": review["display"]["sha256"],
            }
        )
    check(jobs, "No submissions")
    summary = {
        "requests": len(jobs),
        "requested_seconds": 6 * len(jobs),
        "workflow_s": sum(job["run_ms"] for job in jobs) / 1000,
        "npu_hours": round(
            sum(job["npu_count"] * job["run_ms"] for job in jobs) / 3_600_000,
            6,
        ),
    }
    print(summary)
    (folder / "logs" / "audit.json").write_text(
        json.dumps({**summary, "jobs": jobs}, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()

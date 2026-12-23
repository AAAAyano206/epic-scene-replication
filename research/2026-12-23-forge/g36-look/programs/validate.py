#!/usr/bin/env python3
"""Validate that the published G36 controls, jobs, and deliverables agree."""
from pathlib import Path
import hashlib
import json
import subprocess as sp


HERE = Path(__file__).resolve().parents[1]
NAMES = ("a-plain", "a-chassis", "b-plain", "b-chassis")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def probe(path: Path) -> dict:
    process = sp.run(
        [
            "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate,nb_read_frames:format=duration",
            "-of", "json", str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(process.stdout)
    stream = payload["streams"][0]
    return {
        "sha256": digest(path),
        "bytes": path.stat().st_size,
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "fps": stream["r_frame_rate"],
        "frames": int(stream["nb_read_frames"]),
        "duration_s": float(payload["format"]["duration"]),
    }


def main() -> None:
    evidence = json.loads((HERE / "evidence" / "depth.json").read_text())
    controls = {
        "plain-depth.mp4": HERE / "inputs" / "plain-depth.mp4",
        "chassis-depth.mp4": HERE / "inputs" / "chassis-depth.mp4",
    }
    assert evidence["condition_sha256"] == digest(controls["chassis-depth.mp4"])
    assert evidence["changed_depth_frames"] == 129
    assert evidence["maximum_changed_depth_pixels"] == max(evidence["changed_depth_pixels"])

    jobs = {}
    for name in NAMES:
        record = json.loads((HERE / "runs" / f"{name}.json").read_text())
        control = controls[record["control_name"]]
        prompt = (HERE / record["prompt_name"]).read_text().strip().encode()
        movie = HERE / "runs" / f"{name}.mp4"
        assert record["status"] == "completed"
        assert record["parameters"]["model"] == "nvidia/Cosmos3-Nano-Sim-Transfer"
        assert record["parameters"]["seed"] == "9653631"
        assert record["input_sha256"] == digest(control)
        assert record["prompt_sha256"] == hashlib.sha256(prompt).hexdigest()
        assert record["output_sha256"] == digest(movie)
        jobs[name] = {
            "elapsed_s": record["elapsed_s"],
            "control_sha256": record["input_sha256"],
            "prompt_sha256": record["prompt_sha256"],
            "result": probe(movie),
        }

    deliverables = {}
    for path in sorted((HERE / "outputs").glob("*.mp4")):
        details = probe(path)
        expected_frames = 120
        expected_duration = 20.0 if path.stem.endswith("-slow") else 4.0
        assert details["frames"] == expected_frames
        assert abs(details["duration_s"] - expected_duration) < 0.02
        deliverables[path.name] = details
    assert set(deliverables) == {
        *(f"{name}.mp4" for name in NAMES),
        *(f"{name}-slow.mp4" for name in NAMES),
        "compare.mp4", "compare-slow.mp4",
    }
    assert (HERE / "analysis.json").is_file()
    assert (HERE / "outputs" / "review.jpg").is_file()

    manifest = {
        "experiment": "g36-look",
        "condition_evidence": {
            "changed_frames": evidence["changed_depth_frames"],
            "maximum_changed_pixels": evidence["maximum_changed_depth_pixels"],
            "chassis_depth_sha256": evidence["condition_sha256"],
        },
        "jobs": jobs,
        "deliverables": deliverables,
        "checks": [
            "all four jobs completed with the same model and seed",
            "every job input, prompt, and output hash matches its request record",
            "all public videos decode to 120 frames at the documented duration",
        ],
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("validated", len(jobs), "jobs and", len(deliverables), "videos")


if __name__ == "__main__":
    main()

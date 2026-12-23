#!/usr/bin/env python3
"""Audit the neural-material deliverables without requiring a GPU."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def probe(path: Path) -> dict:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
        "-show_entries", "format=duration", "-of", "json", str(path)
    ])
    return json.loads(raw)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    expected = {
        "material-120.mp4": ("120/1", "480", 4.0),
        "material.mp4": ("24/1", "96", 4.0),
        "material-slow.mp4": ("30/1", "480", 16.0),
        "compare.mp4": ("24/1", "96", 4.0),
        "compare-slow.mp4": ("30/1", "480", 16.0),
    }
    manifest = {}
    for name, (rate, frames, duration) in expected.items():
        path = ROOT / "outputs" / name
        data = probe(path)
        stream = data["streams"][0]
        assert stream["r_frame_rate"] == rate, (name, stream)
        assert stream["nb_frames"] == frames, (name, stream)
        assert abs(float(data["format"]["duration"]) - duration) < .02
        manifest[name] = {"sha256": sha(path), "bytes": path.stat().st_size,
                          "fps": rate, "frames": int(frames), "duration_s": duration}
    a = json.loads((ROOT / "evidence" / "metrics-a.json").read_text())
    b = json.loads((ROOT / "evidence" / "metrics-b.json").read_text())
    assert a["holdout_frames"] == b["holdout_frames"]
    assert a["holdout_l1_after"] < a["holdout_l1_before"]
    assert b["holdout_l1_after"] < b["holdout_l1_before"]
    application = json.loads((ROOT / "evidence" / "apply.json").read_text())
    assert application["independent_input_frames"] == 480
    manifest["selected_variant"] = "A"
    manifest["selection_reason"] = "nearly tied holdout L1, lower edge delta"
    (ROOT / "evidence" / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print("audited", len(expected), "videos; selected A", a["edge_delta"], b["edge_delta"])


if __name__ == "__main__":
    main()

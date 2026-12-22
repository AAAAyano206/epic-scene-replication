#!/usr/bin/env python3
"""Run the G0 judge on historical videos and injected controls."""

from __future__ import annotations

import argparse
import sys
import json
import subprocess as sp
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parents[4])
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "evidence")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    source = args.project / "research/2026-12-22-keelson/outputs/coherent.mp4"
    injected = args.project / ".runtime/rsi-g0-injected"
    sp.run([sys.executable, str(root / "worker/inject.py"), str(source), str(injected)], check=True)
    old = {
        "light": args.project / "research/2026-12-22-negative/outputs/final.mp4",
        **{
            name: args.project / f"research/2026-12-22-keelson/outputs/{name}.mp4"
            for name in ["identity", "touch", "memory", "retake", "coherent"]
        },
    }
    manifest = json.loads((injected / "manifest.json").read_text())
    videos = [f"{name}={path}" for name, path in old.items()]
    videos += [f"{name}={item['path']}" for name, item in manifest.items()]
    sp.run([sys.executable, str(root / "worker/judge.py"), "--out", str(args.out), *videos], check=True)
    sp.run([sys.executable, str(root / "worker/paired.py")], check=True)
    results = {name: json.loads((args.out / f"{name}.json").read_text()) for name in [*old, *manifest]}
    checks = {
        "duplicate_detected": 64 in (
            results["fault-duplicate"]["integrity"]["exact_duplicate_frames"]
            + results["fault-duplicate"]["integrity"]["near_duplicate_frames"]
        ),
        "blur_detected": bool(results["fault-blur"]["temporal_flags"]["blur_outliers"]),
        "exposure_detected": bool(results["fault-exposure"]["temporal_flags"]["exposure_step_outliers"]),
        "reencode_not_hard_failed": results["control-reencode"]["machine_disposition"] != "fail",
        "smooth_exposure_not_hard_failed": results["control-exposure-ramp"]["machine_disposition"] != "fail",
    }
    report = {
        "schema": "rsi-g0-calibration-v1",
        "checks": checks,
        "passed": all(checks.values()),
        "known_limits": {
            "fault-rear-jump": "retained as visual calibration; generic temporal flags do not prove object identity",
            "fault-damage-creep": "retained as visual calibration; a car-coordinate damage tracker is required",
            "fault-early-spark": "orange-pixel timing is evidence only and cannot prove physical contact",
            "historical-double-tail": "requires blind semantic review; not claimed as machine-detected",
            "historical-roof-landing": "requires blind semantic review; not claimed as machine-detected",
        },
    }
    (args.out / "calibration.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Acceptance checks for the independent sample-orchestra v2 score."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    receipt = json.loads((args.output_dir / "audio-receipt-v2.json").read_text(encoding="utf-8"))
    score = receipt["outputs"]["score"]
    assert score["duration_seconds"] == 300.0
    assert score["sample_rate"] == 48_000
    assert score["channels"] == 2
    assert score["bits_per_sample"] == 24
    assert score["true_peak_dbtp"] is not None and score["true_peak_dbtp"] <= -1.0
    assert len(receipt["assets_used"]) >= 18
    assert all(asset["license"] == "CC0 1.0" for asset in receipt["assets_used"])
    window = receipt["composition"]["rejected_window_188_200"]
    assert window["metallic_events"] == 0
    assert window["unique_timpani_gains"] >= 4
    assert len(window["events"]) == 4
    assert all(event["type"].startswith("timpani") for event in window["events"])
    assert receipt["composition"]["preexisting_song_or_score"] is False
    assert receipt["resource_report"]["max_resident_mb"] < 700
    assert receipt["resource_report"]["threads_requested"] == 1
    print(
        json.dumps(
            {
                "v2_contract": "pass",
                "assets_used": len(receipt["assets_used"]),
                "188_200_metallic_events": window["metallic_events"],
                "188_200_unique_timpani_gains": window["unique_timpani_gains"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

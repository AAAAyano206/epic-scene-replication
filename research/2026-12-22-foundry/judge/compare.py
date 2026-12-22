#!/usr/bin/env python3
"""Compare two frozen diagnosis reports without relaxing the acceptance gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def compare(before: dict, after: dict) -> dict:
    if before.get("schema") != "foundry-diagnosis-v1" or after.get("schema") != "foundry-diagnosis-v1":
        raise ValueError("both inputs must be foundry-diagnosis-v1")
    old = {row["code"]: row for row in before["ranked_problems"]}
    new = {row["code"]: row for row in after["ranked_problems"]}
    if old.keys() != new.keys():
        raise ValueError("diagnostic event sets differ")
    rows = []
    for code in sorted(old):
        delta = round(float(new[code]["severity"]) - float(old[code]["severity"]), 2)
        rows.append({"code": code, "before": old[code]["severity"],
                     "after": new[code]["severity"], "delta": delta,
                     "change": "improved" if delta <= -5 else "regressed" if delta >= 5 else "inconclusive"})
    integrity_regression = any(after["integrity"].get(key) and not before["integrity"].get(key)
                               for key in ("exact_duplicate_frames", "near_duplicate_frames", "severe_blur_frames"))
    improved = [row["code"] for row in rows if row["change"] == "improved"]
    regressed = [row["code"] for row in rows if row["change"] == "regressed"]
    eligible = bool(improved) and not regressed and not integrity_regression
    return {
        "schema": "foundry-comparison-v1", "severity_deltas": rows,
        "integrity_regression": integrity_regression,
        "candidate_for_visual_review": eligible,
        "automatic_pass": False,
        "reason": ("one or more cues improved without a measured regression; visual and physical review remains mandatory"
                   if eligible else "no isolated improvement, or another frozen cue regressed"),
        "improved": improved, "regressed": regressed,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = compare(json.loads(args.before.read_text()), json.loads(args.after.read_text()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"candidate_for_visual_review": result["candidate_for_visual_review"],
                      "improved": result["improved"], "regressed": result["regressed"]}))


if __name__ == "__main__":
    main()

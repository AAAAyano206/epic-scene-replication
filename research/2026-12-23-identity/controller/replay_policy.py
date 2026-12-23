#!/usr/bin/env python3
"""Rebuild policy.json deterministically from the base rules + recorded evidence.

Only used after a controller-logic change (like equivalence escalation v6); it never
changes verdicts or acceptance gates. Keeps an archive of the pre-replay policy.
"""
import copy, json, shutil, time
from pathlib import Path
import loop as L

HERE = Path(__file__).resolve().parent

def main():
    state, cur = L.load()
    archive = HERE / "policy-pre-replay.json"
    if not archive.exists():
        shutil.copy2(HERE / "policy.json", archive)
    base = {"version": 1, "min_gain_px": cur["min_gain_px"], "orange_flag_px": cur["orange_flag_px"],
            "revision_log": [copy.deepcopy(cur["revision_log"][0])],
            "rules": [copy.deepcopy(r) for r in cur["rules"] if "added_version" not in r]}
    for rnd in ("g001", "g002", "g003", "g004", "g005"):
        rec = state["rounds"][rnd]
        before = base["version"]
        changed = L.revise_policy(base, rec)
        rec["policy_revised_after"] = base["version"] if changed else before
        print(rnd, "v", before, "->", base["version"], "changed", changed)
    state["policy_version"] = base["version"]
    state["next"] = L.next_action(state, base)
    state["policy_replayed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    L.save(state, base)
    print("replayed policy version", base["version"], "archive", archive.name)

if __name__ == "__main__":
    main()

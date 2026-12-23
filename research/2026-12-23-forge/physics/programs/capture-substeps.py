#!/usr/bin/env python3
"""Replay unmodified Spindle dynamics and capture 1,440 Hz roof contacts.

The source solver is imported read-only.  Wrapping ``mj_contactForce`` records
the same forces that the solver consumes without adding a force or changing a
state.  The replay summary must match the published four-second parent before
the trace is accepted.
"""
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np


ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / "research/2026-12-23-spindle/free/programs/hook.py"
PARENT = ROOT / "research/2026-12-23-spindle/free/evidence/chosen.json"
OUT = Path(__file__).resolve().parents[1] / "evidence"


def main() -> None:
    sys.path.insert(0, str(SOURCE.parent))
    spec = importlib.util.spec_from_file_location("spindle_frozen_hook", SOURCE)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    original = module.world.mj.mj_contactForce
    roof = np.zeros((5760, 4), dtype="f8")
    peaks = np.zeros_like(roof)
    calls = np.zeros((5760, 4), dtype="u2")

    def capture(model, data, contact_id, result):
        original(model, data, contact_id, result)
        contact = data.contact[contact_id]
        names = {model.geom(int(contact.geom1)).name, model.geom(int(contact.geom2)).name}
        if "road" not in names:
            return
        rails = [int(name[4:]) for name in names if name.startswith("rail")]
        if len(rails) != 1:
            return
        step = int(np.clip(round(float(data.time) * 1440.0) - 1, 0, 5759))
        pillar = rails[0]
        normal = max(float(result[0]), 0.0)
        roof[step, pillar] += normal
        peaks[step, pillar] = max(peaks[step, pillar], normal)
        calls[step, pillar] += 1

    module.world.mj.mj_contactForce = capture
    try:
        parent_document = json.loads(PARENT.read_text())
        replay = module.sample(parent_document["active"]["inputs"])
    finally:
        module.world.mj.mj_contactForce = original
    parent = parent_document["active"]
    # Use the solver's rounded public summary as a strict replay identity check.
    assert replay == parent, (replay, parent)

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "roof-loads-1440.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["step", "time_s", "f0_N", "f1_N", "f2_N", "f3_N",
                         "peak0_N", "peak1_N", "peak2_N", "peak3_N",
                         "calls0", "calls1", "calls2", "calls3"])
        for step in range(5760):
            writer.writerow([step, step / 1440.0, *roof[step], *peaks[step], *calls[step]])
    summary = {
        "source_solver": str(SOURCE.relative_to(ROOT)),
        "source_replay_matches_parent_summary": True,
        "steps": 5760,
        "nonzero_step_pillars": int(np.count_nonzero(roof)),
        "first_active_step": int(np.flatnonzero(roof.sum(1) > 0)[0]),
        "last_active_step": int(np.flatnonzero(roof.sum(1) > 0)[-1]),
        "max_instantaneous_N": roof.max(0).tolist(),
        "mean_of_substeps_N": roof.reshape(480, 12, 4).mean(1).max(0).tolist(),
    }
    (OUT / "substep-capture.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

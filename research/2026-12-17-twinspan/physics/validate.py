#!/usr/bin/env python3
"""Structural acceptance checks for the frozen Twinspan physics cache."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import clearance

import numpy as np


HERE = Path(__file__).resolve().parent
cache = HERE / "state.npz"
x = np.load(cache, allow_pickle=False)
state = x["state"]
tension = x["tension"]
distance = x["rope_distance"]
slack = x["rope_slack"]
names = [str(v) for v in x["names"]]
events = json.loads((HERE / "events.json").read_text())
audit = json.loads((HERE / "audit.json").read_text())

sweep=clearance.audit()
(HERE/"clearance.json").write_text(json.dumps(sweep,indent=2)+"\n")
checks = {
    "state_shape": list(state.shape) == [7681, 13, 11],
    "tension_shape": list(tension.shape) == [7681, 2],
    "names": names == ["gold", "blue", "vault"] + [f"police{i}" for i in range(10)],
    "finite": bool(np.isfinite(state).all() and np.isfinite(tension).all()),
    "nonnegative_tension": bool((tension >= 0).all()),
    "slack_has_zero_tension": bool((tension[slack > 1e-4] < 1e-3).all()),
    "rope_extension_bounded": bool(distance.max() < 5.0),
    "rig_stays_in_road": bool(np.max(np.abs(state[:, :3, 0])) < 15.5),
    "all_police_stay_between_curbs": bool(np.max(np.abs(state[:, 3:, 0])) < 16.0),
    "hero_running_height": bool(np.max(np.abs(state[:, :2, 2])) < .04),
    "vault_bottom_height": bool(state[:, 2, 2].min() > -.01 and state[:, 2, 2].max() < .04),
    "cables_clear_of_all_police_boxes": all(not entry["intersections_at_57mm"] for entry in sweep),
    "routed_cable_length": all(entry["max_arc_error_m"]<.025 for entry in sweep),
    "cables_above_ground": all(entry["min_z_m"]>=.039 for entry in sweep),
    "vault_sweeps_interceptor": any(e["a"]=="vault" and e["b"]=="police9" and e["impulse"]>20000 for e in events),
    "opposing_yaw": np.degrees(state[6200:,2,3]).min().item() < -30 and np.degrees(state[6200:,2,3]).max().item()>30,
    "outward_split": np.ptp(state[:,1,0]-state[:,0,0]).item()>3.,
    "vault_hit_first_pursuer": any(e["a"] == "vault" and e["b"] == "police0" and 19 < e["t"] < 21 for e in events),
    "roadblock_collision_near_rig": any(44 < e["t"] < 47 for e in events),
    "late_vault_collision": any(e["a"] == "vault" and e["b"] == "police8" and 58 < e["t"] < 61 for e in events),
    "first_wreck_does_not_rejoin": bool(np.ptp(state[2640:, 3, 1]) < .2 and state[-1, 3, 10] < .1),
    "escape_continues": bool(np.all(state[-1, :3, 1] > 1500) and np.all(state[-1, :3, 10] > 20)),
}
result = {
    "file": str(cache.relative_to(HERE.parent.parent.parent)),
    "size": cache.stat().st_size,
    "sha256": hashlib.sha256(cache.read_bytes()).hexdigest(),
    "superseded_centre_warning": {"threshold_m": 3.5, "observed_m": min(audit["police_min_centre_to_rope_m"]),
                            "note": "Centre proximity prompts an oriented geometry check. See clearance.json for the swept cables at each 120 Hz sample."},
    "checks": checks,
    "passed": all(checks.values()),
}
(HERE / "validation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(result, ensure_ascii=False, indent=2))
raise SystemExit(0 if result["passed"] else 1)

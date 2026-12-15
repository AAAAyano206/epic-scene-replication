"""Recreate the take and test causal dependence on the second collision."""

import json
from pathlib import Path
from time import monotonic
import numpy as np
from solve import run, BASE


def summarize(case):
    poses = np.array([frame["black"] for frame in case["stream"]])
    transitions = [int(i + 1) for i in np.where(np.diff(np.signbit(poses[:, -1])))[0]]
    return {
        "min_up_z": float(poses[:, -1].min()),
        "final_up_z": float(poses[-1, -1]),
        "peak_z_of_root_m": float(poses[:, 2].max()),
        "lateral_passage_times_s": [round(i / case["samples"], 4) for i in transitions],
        "vehicle_contacts": [
            dict(
                t=round(e["at"], 5),
                pair=e["pair"],
                normal_impulse_Ns=round(e["impulse"], 2),
            )
            for e in case["events"]
            if not any(v.startswith(("road", "curb")) for v in e["pair"])
        ],
        "deepest_contact_proxy_m": max(e["depth"] for e in case["events"]),
        "inversion": bool(poses[:, -1].min() < -0.9),
    }


if __name__ == "__main__":
    log = BASE / "logs"
    saved = json.loads((log / "simulation.json").read_text())
    starts = saved["params"]
    h = monotonic()
    result = {}
    for key, change in [
        ("main", {}),
        ("without-amber-contact", dict(lag=400)),
        ("20cm-left", dict(black=starts["black"] - 0.20)),
        ("20cm-right", dict(black=starts["black"] + 0.2)),
        ("original-default", None),
    ]:
        params = {} if change is None else {**starts, **change}
        case, xml = run(7.65, **params)
        result[key] = summarize(case)
        if key == "main":
            assert case["stream"] == saved["stream"]
            assert xml == (log / "dynamics.xml").read_text()
            assert result[key]["inversion"] and result[key]["final_up_z"] < -0.9
            assert [e["pair"] for e in case["events"][:3]] == [
                ("black", "silver"),
                ("bus", "silver"),
                ("amber", "black"),
            ]
            assert len(result[key]["lateral_passage_times_s"]) >= 3
        if key == "without-amber-contact":
            assert not any("amber" in e["pair"] for e in case["events"])
            assert not result[key]["inversion"]
        print(
            key,
            result[key]["min_up_z"],
            result[key]["final_up_z"],
            result[key]["lateral_passage_times_s"],
            len(result[key]["vehicle_contacts"]),
        )
    result["seconds"] = monotonic() - h
    (log / "counterfactual.json").write_text(json.dumps(result, indent=2))
    Path(log / "take.json").write_text(json.dumps(starts, indent=2))

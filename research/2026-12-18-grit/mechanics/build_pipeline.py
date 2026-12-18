#!/usr/bin/env python3
"""Rebuild every render-facing cache from one accepted progressive solve."""
from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def run(*command: object, log: Path) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w") as stream:
        subprocess.run([str(value) for value in command], stdout=stream, stderr=subprocess.STDOUT, check=True)


def add_roadside_contact_audit(solver: Path) -> None:
    """Instrument the staged impact island without editing its shared source."""
    text = solver.read_text()
    replacements = {
        "triggers=[];max_speed=0.": (
            "triggers=[];max_speed=0.;contact_depth=defaultdict(float);"
            "contact_steps=defaultdict(int)"
        ),
        "        g=model.geom_bodyid[data.contact.geom]\n": """        g=model.geom_bodyid[data.contact.geom]
        for contact_index,(body_a,body_b) in enumerate(g):
            vehicle_body=None
            if 0<body_a<=count and body_b>=propstart:vehicle_body=int(body_a)
            elif 0<body_b<=count and body_a>=propstart:vehicle_body=int(body_b)
            if vehicle_body is not None:
                global_body=int(used[vehicle_body-1])
                contact_steps[global_body]+=1
                contact_depth[global_body]=max(
                    contact_depth[global_body],
                    max(0.,-float(data.contact[contact_index].dist)))
""",
        "                kind=items[ix]['kind']\n": """                kind=items[ix]['kind']
                cause_body_index=(int(used[other_body-1])
                    if 0<other_body<=count else None)
""",
        "                    bay=int(group),impulse=round(items[ix]['mass']*relative,3)))": (
            "                    bay=int(group),impulse=round(items[ix]['mass']*relative,3),"
            "cause_body_index=cause_body_index))"
        ),
        "    return dict(start=f0,end=f1,items=items,displaced=int(awake.sum()),peak_m_s=round(max_speed,2)),result,triggers": """    return dict(start=f0,end=f1,items=items,displaced=int(awake.sum()),peak_m_s=round(max_speed,2),
        vehicle_prop_contact_steps={str(k):int(v) for k,v in contact_steps.items()},
        maximum_vehicle_prop_penetration_m={str(k):round(float(v),6) for k,v in contact_depth.items()}),result,triggers""",
    }
    for old, new in replacements.items():
        if text.count(old) != 1:
            raise RuntimeError(f"impact solver audit anchor changed: {old[:60]!r}")
        text = text.replace(old, new)
    solver.write_text(text)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--python", type=Path, required=True)
    parser.add_argument("--candidate-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.candidate_source / "candidate.json", output / "solver.json")
    pack = output / "pack"
    run(
        args.python, ROOT / "research/2026-12-18-harbor/dynamics/build.py",
        args.candidate_source, pack, "--allow-unlocked-source", "--start", "51", "--end", "64",
        log=output / "pack.log",
    )
    structure = output / "structure/structure-cache.npz"
    run(
        args.python, ROOT / "research/2026-12-17-switchyard/structure/build.py",
        "--state", pack / "full-remapped/state.npz",
        "--events", pack / "full-remapped/events.json",
        "--output", structure,
        log=output / "structure/build.log",
    )
    impact = output / "impact"
    impact.mkdir(parents=True, exist_ok=True)
    staged_solver = impact / "solve.py"
    shutil.copyfile(ROOT / "research/2026-12-18-slipway/solve/impact/solve.py", staged_solver)
    add_roadside_contact_audit(staged_solver)
    run(
        args.python, staged_solver, pack / "full-remapped/state.npz",
        log=impact / "solve.log",
    )
    mechanics = output / "mechanics-cache.npz"
    run(
        args.python, ROOT / "research/2026-12-18-slipway/mechanics/build.py",
        "--state", pack / "full-remapped/state.npz",
        "--events", pack / "full-remapped/events.json",
        "--structure", structure,
        "--output", mechanics,
        log=output / "mechanics-build.log",
    )
    run(
        args.python, Path(__file__).with_name("validate_candidate.py"),
        "--pack", pack / "full-remapped",
        "--structure", structure,
        "--impact", impact,
        "--mechanics", mechanics,
        "--solver", output / "solver.json",
        "--output", output / "validation.json",
        log=output / "validate.log",
    )
    print(output / "validation.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

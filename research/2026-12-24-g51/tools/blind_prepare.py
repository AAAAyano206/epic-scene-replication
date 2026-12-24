#!/usr/bin/env python3
"""Create deterministic blind names, private mapping, and director-ready list for one gen."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
import time
from pathlib import Path

G49 = Path(__file__).resolve().parents[1]
ROOT = G49.parents[1]
PRIV = ROOT / ".runtime/g51"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", default="g1")
    a = ap.parse_args()
    gen = a.gen
    plan_path = G49 / "controller/rounds" / f"{gen}-plan.json"
    if not plan_path.is_file():
        plan_path = G49 / "controller" / f"{gen}-plan.json"
    plan = json.loads(plan_path.read_text())
    names = [t["name"] for t in plan["tasks"]]
    for n in names:
        for rel in (f"media/{n}-96.mp4", f"media/{n}-slow4x.mp4", f"takes/{n}.mp4"):
            if not (G49 / rel).is_file():
                raise SystemExit(f"missing {rel}")
    sha_file = G49 / "controller/rounds" / f"{gen}-plan.sha256"
    if not sha_file.is_file():
        sha_file = G49 / "controller" / f"{gen}-plan.sha256"
    rng = random.Random(int((plan.get("plan_sha256") or sha_file.read_text()).strip()[:16], 16))
    shuffled = names[:]
    rng.shuffle(shuffled)
    mapping = {n: f"{gen}-v{i:02d}" for i, n in enumerate(shuffled, 1)}
    map_path = PRIV / f"blind-{gen}.json"
    if map_path.exists():
        old = json.loads(map_path.read_text())
        if old != mapping:
            raise SystemExit("existing blind map differs; refusing to overwrite")
    map_path.write_text(json.dumps(mapping, indent=2, ensure_ascii=False) + "\n")
    ready = PRIV / f"ready-{gen}"
    if ready.exists():
        shutil.rmtree(ready)
    ready.mkdir(parents=True)
    lines = [
        f"G51 {gen} blind review inputs ({time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())})",
        "Blind IDs only; no arm labels here. Each entry has 96-frame 24fps original-speed 1344x624 and 4x frame-hold slow motion 384f/16s.",
        ("Review protocol: research/2026-12-24-g51/g2-prereg.md and g2-method-report.md; original frozen gates in README.md are unchanged. Record blind verdict/confidence, signed_roll_visual, structure/timing/appearance fields, ground_spark_readout, and nospark_control_toggle_not_confirmed. Reviewer must remain blind to arm; do not derive labels from filenames." if gen == "g2" else "Review protocol: research/2026-12-24-g51/README.md frozen gates and tools/signed_roll.py. Record blind verdict/confidence, signed_roll_visual, structure/timing/appearance fields, and ground_spark_readout: pass=contact-linked sparks readable at expected times, absent_expected=no sparks visible in a structurally valid clip, otherwise fail/unknown. Reviewer must remain blind to arm; do not derive labels from filenames."),
        "",
    ]
    for n in names:
        bid = mapping[n]
        for suffix in ("-96.mp4", "-slow4x.mp4"):
            shutil.copy2(G49 / "media" / f"{n}{suffix}", ready / f"{bid}{suffix}")
        lines.append(f"- {bid}: {bid}-96.mp4 (original speed) | {bid}-slow4x.mp4 (4x)")
    (ready / "LIST.txt").write_text("\n".join(lines) + "\n")
    manifest = {
        "gen": gen,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "plan_sha256": plan.get("plan_sha256") or (G49 / "controller" / f"{gen}-plan.sha256").read_text().strip(),
        "blind_map_sha256": sha(map_path),
        "ready_dir": f".runtime/g51/ready-{gen}",
        "blind_ids": [mapping[n] for n in names],
        "items": {
            mapping[n]: {
                "original_speed_sha256": sha(ready / f"{mapping[n]}-96.mp4"),
                "slow4x_sha256": sha(ready / f"{mapping[n]}-slow4x.mp4"),
            }
            for n in names
        },
    }
    (ready / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"gen": gen, "ready": str(ready), "blind_ids": manifest["blind_ids"], "blind_map_sha256": manifest["blind_map_sha256"]}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

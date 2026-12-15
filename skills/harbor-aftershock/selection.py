"""The edit decision list for joining the two passes with their trim pickups."""

from core import LOG, OUT, CACHE, read, sha, write
from pathlib import Path
import subprocess, sys, json


def timeline():
    base = read(LOG / "aftershock.json")
    corner = read(LOG / "corner.json")
    assert corner["source_sha"] == base["sha"]
    all_files = {"aftershock": base, "corner": corner}
    cuts = {
        i: ("corner" if i in corner["frames"] else "aftershock") for i in range(384)
    }
    for name, row in read(LOG / "press.json").items():
        assert (
            not row["intersections"]
            and row["source_sha"] == all_files[row["source"]]["sha"]
        )
        for f in row["frames"]:
            assert cuts[f] == row["source"]
            cuts[f] = name
        all_files[name] = row
    for name, info in all_files.items():
        assert not info["external"] and sha(OUT / (name + ".blend")) == info["sha"]
    return {i: dict(take=name, sha=all_files[name]["sha"]) for i, name in cuts.items()}


def render_pickups():
    # Keep overrides in their own folder so a resumed main pass never
    # invalidates verified extra frames. stage.py checks the source and PNG.
    plan = timeline()
    log = CACHE / "trim-render.log"
    with log.open("a") as stream:
        for name in ["plate-fix", "sill-fix"]:
            ids = [str(i) for i, r in plan.items() if r["take"] == name]
            cmd = [
                sys.executable,
                str(Path(__file__).with_name("stage.py")),
                "--scene",
                name,
                "--tag",
                "touch",
                "--width",
                "1280",
                "--spp",
                "6",
                "--frames",
                *ids,
            ]
            subprocess.run(cmd, check=True, stdout=stream, stderr=subprocess.STDOUT)


def select(partial=False):
    plan = timeline()
    picked = {}
    for directory in ["picture", "touch"]:
        path = OUT / directory / "receipts.jsonl"
        if not path.exists():
            continue
        for row in map(json.loads, path.read_text().splitlines()):
            i = row["frame"]
            if row["source_sha"] != plan[i]["sha"]:
                continue
            picked[i] = {**row, "folder": directory, "take": plan[i]["take"]}
    if not partial:
        assert set(picked) == set(plan), sorted(set(plan) - set(picked))
        write(LOG / "edit.json", plan)
    return picked

"""Recount the collision graph and source checksums, including rejected passes."""

from reel import (
    OUT,
    BASE,
    PREV,
    LOG,
    ROOT,
    SOURCE,
    TIMES,
    Take,
    sha,
    write,
    read,
    frame,
)
import math, json
from collections import defaultdict


def vehicle_contacts(d):
    names = set(d["starts"])
    return [e for e in d["events"] if set(e["pair"]) <= names]


def graph(d):
    cars = set(d["starts"])
    extras = set(d["mapping"])
    rows = vehicle_contacts(d)
    seen = {"black"}
    while True:
        n = len(seen)
        for e in rows:
            if seen.intersection(e["pair"]):
                seen.update(e["pair"])
        if n == len(seen):
            break
    assert seen == cars
    extra = [e for e in rows if extras.intersection(e["pair"])]
    totals = defaultdict(float)
    for e in extra:
        totals["+".join(e["pair"])] += e["impulse"]
    repeat = next(
        e for e in rows if e["at"] > 5 and set(e["pair"]) == {"amber", "black"}
    )
    return dict(
        cars=len(cars),
        reachable=sorted(seen),
        events=len(rows),
        distinct_pairs=len(set(tuple(sorted(e["pair"])) for e in rows)),
        extra_events=len(extra),
        extra_pairs=len(totals),
        impulse_ns=round(sum(totals.values()), 3),
        impulse_by_pair={k: round(v, 3) for k, v in totals.items()},
        amber_to_black_s=repeat["at"],
        amber_to_black_frame=round(frame(repeat["at"])),
        when=[
            dict(
                pair=e["pair"],
                contact=e["at"],
                screen_s=round(frame(e["at"]) / 24, 4),
                film_frame=round(frame(e["at"])),
                peak_frame=round(frame(e["peak_t"])),
                last_frame=round(frame(e["last"])),
                impulse_ns=round(e["impulse"], 2),
            )
            for e in rows
        ],
    )


def compare():
    main = read(LOG / "pileup.json")
    control = read(LOG / "counter-a1.json")
    a, b = map(graph, [main, control])
    index = round(TIMES[-1] * 96)
    shift = {
        k: round(
            math.dist(main["stream"][index][k][:2], control["stream"][index][k][:2]), 4
        )
        for k in control["starts"]
    }
    delay = b["amber_to_black_s"] - a["amber_to_black_s"]
    assert a["cars"] == 10 and b["cars"] == 9 and delay > 0.25 and shift["b2"] > 5.0
    takes = [Take(LOG / name) for name in ("pileup.json", "counter-a1.json")]
    poses = {
        str(i): [
            dict(
                position_m=x.paths["black"][i, :3].round(6).tolist(),
                up_z=float(x.paths["black"][i, 16]),
            )
            for x in takes
        ]
        for i in (393, 416, 460, 479)
    }
    assert poses["460"][0]["up_z"] < 0 and poses["460"][1]["up_z"] > 0.99
    facts = dict(
        full=a,
        removed=b,
        film_end_physics_s=float(TIMES[-1]),
        index=index,
        nearest_sample_physics_s=index / 96,
        shift_m=shift,
        black_full_then_removed=poses,
        interpolated_end_shift_b2_m=math.dist(*(t.paths["b2"][-1, :2] for t in takes)),
        delay_s=round(delay, 6),
        relative_impulse_change=round(b["impulse_ns"] / a["impulse_ns"] - 1, 6),
    )
    write(LOG / "causality.json", facts)
    for branch in (a, b):
        print(
            {
                k: v
                for k, v in branch.items()
                if k not in ("when", "impulse_by_pair", "reachable")
            }
        )
    print("shift", shift, "delay", delay)


def inventory():
    files = [
        SOURCE,
        PREV / "outputs/aftershock.mp4",
        ROOT / "docs/00-源起.md",
        BASE.parent / "2026-12-14-harbor-impact/logs/simulation.json",
        BASE.parent / "2026-12-14-harbor-impact/logs/take.json",
    ]
    files += [
        ROOT / ".runtime/impact" / s
        for s in [
            "motors-family-sedan-import-full.glb",
            "motors-suv-import-full.glb",
            "sound/crash.mp3",
            "sound/rev.mp3",
        ]
    ]
    files += [
        LOG / n
        for n in [
            "pileup.xml",
            "pileup.json",
            "counter-a1.xml",
            "counter-a1.json",
            "secondary.xml",
            "secondary.json",
            "secondary-control.xml",
            "secondary-control.json",
            "selection.json",
            "cut.json",
            "timeline.json",
        ]
    ]
    files += (
        list(sorted(OUT.glob("*.blend")))
        + list(sorted(OUT.glob("*.npz")))
        + list(sorted(OUT.glob("*.wav")))
        + list(sorted(OUT.glob("*.mp4")))
    )
    write(
        LOG / "files.json",
        {
            str(p.relative_to(ROOT)): dict(bytes=p.stat().st_size, sha256=sha(p))
            for p in files
        },
    )
    assert (
        sha(ROOT / "docs/00-源起.md")
        == "bd2d2ddde4bfef40da5022dc92f758d8f74552794b243e0d129fe55cd1b5012f"
    )
    if (LOG / "frames.json").exists():
        passes = {}
        for log in sorted(OUT.glob("*/receipts.jsonl")):
            rows = [json.loads(t) for t in log.read_text().splitlines()]
            passes[log.parent.name] = dict(
                rendered=len(rows), seconds=round(sum(x["seconds"] for x in rows), 3)
            )
        final = read(LOG / "frames.json")
        write(
            LOG / "timing.json",
            dict(
                passes=passes,
                seconds=round(sum(v["seconds"] for v in passes.values()), 3),
                successful_png=sum(v["rendered"] for v in passes.values()),
                selected_seconds=round(sum(v["seconds"] for v in final), 3),
                selected_frames=len(final),
            ),
        )


if __name__ == "__main__":
    compare()
    inventory()

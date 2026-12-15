"""Verify film timing, all frame receipts, masks of ground contacts and encoded A/V."""

import hashlib, json, subprocess
from pathlib import Path
import numpy as np
import cv2
from sequence import BASE, LOG, OUT, COUNT, SIM, TIMES, shots, screen, ROOT, TMP
from sheet import build

cv2.setNumThreads(1)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_text())


def receipts(tag):
    log = OUT / tag / "receipts.jsonl"
    return {row["frame"]: row for row in map(json.loads, log.read_text().splitlines())}


def verify_assets():
    inventory = {}
    for name, sha256 in {
        "motors-suv.glb": "f18997c19ba8220f0870456eda66c788b48db29b221113ee75fc57dc56771e41",
        "motors-family-sedan.glb": "0f5f333d67d76db1d4d39d3e19a21313206a32b81573691d378fb5698cfb7671",
        "coach-city-bus.glb": "179db489f1b35c6413f08a676385f86d37478ae4089f204ece1c3fbfd009841c",
    }.items():
        assert sha(TMP / name) == sha256
        inventory[name] = sha256
    assert (
        sha(ROOT / "docs/00-源起.md")
        == "bd2d2ddde4bfef40da5022dc92f758d8f74552794b243e0d129fe55cd1b5012f"
    )
    return inventory


def summarize_contacts():
    contact = read(LOG / "contact-final.json")
    assert len(contact) == COUNT
    floors = {}
    for car in ["black", "silver", "bus", "amber", "red"]:
        z = np.array([contact[str(i)][car][0] for i in range(COUNT)])
        floors[car] = dict(
            minimum_mm=round(float(z.min() * 1e3), 2),
            peak_mm=round(float(z.max() * 1e3), 2),
            lower_than_minus_10mm=int(sum(z < -0.01)),
            test_surface="wheel" if car in ("red", "amber") else "body+wheel",
        )
        assert min(z) > -0.010
    assert all(contact[str(f)]["black"][0] < 0.008 for f in [243, 262, 308, 350, 383])
    assert np.all(np.diff(TIMES) > 0)
    events = [
        dict(
            physical_s=round(r["at"], 5),
            film_s=round(screen(r["at"]), 4),
            nearest_frame=round(24 * screen(r["at"])),
            pair=r["pair"],
            max_proxy_depth_mm=round(r["depth"] * 1e3, 2),
        )
        for r in SIM["events"]
    ]
    return dict(samples=COUNT, floors=floors, events=events)


def check_geometry():
    fitted = read(LOG / "longitudinal-final.json")
    original = read(LOG / "longitudinal-before.json")
    assert set(fitted) == set(original)
    assert all(not row["hits"] for row in fitted.values())
    gaps = [fitted[f"{i:03} amber black"]["shift"] for i in range(186, 191)]
    assert all(0 <= gap < 0.009 for gap in gaps), gaps
    panels = read(LOG / "panels.json")
    assert panels["with_surface_contact"] == 0
    traffic = read(LOG / "traffic.json")
    assert traffic["frames"] == COUNT and not traffic["flagged"]
    debris = read(LOG / "debris.json")
    assert debris["final_under_10cm"] == debris["rigid_count"] == 217
    replay = read(LOG / "counterfactual.json")
    assert (
        replay["main"]["inversion"] and not replay["without-amber-contact"]["inversion"]
    )
    return dict(
        traffic_tests=traffic["tests"],
        pairs_near_contact=panels["pairs_sampled"],
        mesh_intersection_flags=panels["with_surface_contact"],
        longitudinal_pairs=len(fitted),
        before_flags=sum(bool(row["hits"]) for row in original.values()),
        after_flags=sum(bool(row["hits"]) for row in fitted.values()),
        amber_to_black_shift_m=gaps,
        fragments=debris["rigid_count"],
    )


def frame_stats():
    a, b = receipts("take"), receipts("grade")
    assert len(a) == len(b) == COUNT
    sig = sha(OUT / "breakaway.blend")
    corrections = receipts("pickups")
    plan = read(LOG / "pickup.json")
    assert set(corrections) == set(plan["rerender"])
    assert plan["base"] == sig and plan["final"] == sha(OUT / "breakaway-final.blend")
    assert all(
        r["width"] == 1280 and r["spp"] == 5 and r["shutter"] == 0.42
        for r in [*a.values(), *corrections.values()]
    )
    corrected_sig = sha(OUT / "breakaway-final.blend")
    code = sha(Path(__file__).with_name("print_film.py"))
    for i in range(COUNT):
        assert a[i]["source_sha"] == sig
        assert a[i]["sha256"] == sha(OUT / "take" / f"{i:04d}.png")
        if i in corrections:
            assert corrections[i]["source_sha"] == corrected_sig
            assert (
                corrections[i]["sha256"]
                == b[i]["input"]
                == sha(OUT / "pickups" / f"{i:04d}.png")
            )
        else:
            assert a[i]["sha256"] == b[i]["input"]
        assert b[i]["code"] == code and b[i]["sha256"] == sha(
            OUT / "grade" / f"{i:04d}.png"
        )
    cost = {}
    for tag in ["layouts", "layouts2", "contact", "dressed", "take", "pickups"]:
        if (
            tag not in ("take", "pickups")
            and not (OUT / tag / "receipts.jsonl").exists()
        ):
            continue
        entries = receipts(tag)
        cost[tag] = dict(
            count=len(entries),
            seconds=round(sum(r["seconds"] for r in entries.values()), 3),
        )
    assert all(a[i]["camera"] == k for k, lo, hi, *_ in shots() for i in range(lo, hi))
    assert len({r["sha256"] for r in a.values()}) == COUNT
    assert len({r["sha256"] for r in b.values()}) == COUNT
    assert all(r["camera"] == a[i]["camera"] for i, r in corrections.items())
    return cost


def video(p):
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(p),
            "-map",
            "0:v",
            "-map",
            "0:a",
            "-f",
            "null",
            "-",
        ],
        check=True,
    )
    info = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-count_frames",
                "-show_entries",
                "stream=codec_type,codec_name,channels,sample_rate,width,height,nb_read_frames,duration,avg_frame_rate,pix_fmt",
                "-of",
                "json",
                str(p),
            ]
        )
    )["streams"]
    visual, sound = info
    assert (
        visual["width"] == 1280
        and visual["height"] == 576
        and int(visual["nb_read_frames"]) == COUNT
    )
    assert (
        visual["avg_frame_rate"] == "24/1"
        and sound["channels"] == 2
        and sound["sample_rate"] == "48000"
    )
    assert all(abs(float(t["duration"]) - COUNT / 24) < 0.025 for t in info)
    cap = cv2.VideoCapture(str(p))
    last = None
    rows = []
    dest = OUT / "review"
    dest.mkdir(exist_ok=True)
    chosen = {
        0,
        41,
        64,
        90,
        116,
        136,
        144,
        152,
        174,
        190,
        203,
        218,
        231,
        244,
        258,
        267,
        275,
        286,
        302,
        314,
        334,
        348,
        365,
        375,
    }
    for i in range(COUNT):
        ok, pic = cap.read()
        assert ok
        if i in chosen:
            cv2.imwrite(str(dest / f"{i:04d}.png"), pic)
        lum = cv2.cvtColor(
            cv2.resize(pic, (240, 108), interpolation=cv2.INTER_AREA),
            cv2.COLOR_BGR2GRAY,
        )
        delta = float(cv2.absdiff(last, lum).mean()) if last is not None else None
        if i < 377:
            assert (
                lum.mean() > 12 and lum.std() > 8 and (delta is None or delta > 0.12)
            ), (i, lum.mean(), lum.std(), delta)
        rows.append(
            {
                "i": i,
                "mean": round(float(lum.mean()), 3),
                "frame_abs_delta": None if delta is None else round(delta, 3),
            }
        )
        last = lum
    cap.release()
    build(dest, BASE / "shots/film.jpg", sorted(chosen), cols=3, width=482)
    build(
        dest,
        BASE / "shots/impact.jpg",
        [116, 144, 152, 190, 203, 231, 244, 275, 334],
        cols=3,
        width=542,
    )
    (LOG / "video-meter.json").write_text(json.dumps(rows))
    loudness = (
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-nostats",
                "-i",
                str(p),
                "-af",
                "ebur128=peak=true",
                "-vn",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        .stderr.split("Summary:")[-1]
        .split("[out#")[0]
        .strip()
    )
    return dict(
        streams=info,
        frame_count=len(rows),
        min_mean_before_fade=min(r["mean"] for r in rows[:377]),
        loudness=loudness,
        cut_deltas={
            name: rows[start]["frame_abs_delta"] for name, start, *_ in shots()
        },
    )


if __name__ == "__main__":
    p = OUT / "breakaway.mp4"
    audit = dict(
        assets=verify_assets(),
        contacts=summarize_contacts(),
        geometry=check_geometry(),
        render_passes=frame_stats(),
        master=video(p),
        files={
            f.name: dict(bytes=f.stat().st_size, sha256=sha(f))
            for f in [
                p,
                OUT / "breakaway.blend",
                OUT / "breakaway-final.blend",
                OUT / "score.wav",
                OUT / "mix.wav",
                OUT / "debris.npz",
            ]
        },
    )
    (LOG / "delivery.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2))
    print(json.dumps(audit, ensure_ascii=False, indent=1))

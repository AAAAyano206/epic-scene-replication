"""Verify decoded media, task identity, duration, renderer receipts, and frame correspondence."""

import hashlib, json, subprocess as sp
from pathlib import Path
import cv2, numpy as np
from PIL import Image

cv2.setNumThreads(1)
here = Path(__file__).resolve().parent
output = here / "outputs"
logs = here / "logs"


def sha(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def write(filename, payload):
    (logs / filename).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def check_gens():
    stats = []
    ids = set()
    for p in sorted(logs.glob("*-input.json")):
        row = json.loads(p.read_text())
        name = row["name"]
        f = output / "takes" / (name + ".mp4")
        r = json.loads((logs / (name + ".json")).read_text())
        i, a = map(json.loads, (logs / (name + ".jsonl")).read_text().splitlines())
        assert a["prompt_id"] == r["prompt_id"] and r["prompt_id"] not in ids
        ids.add(r["prompt_id"])
        assert r["state"] == "success" and sha(f) == r["sha256"] and r["seed"] == row["seed"]
        assert hashlib.sha256(row["prompt"].encode()).hexdigest() == r["prompt_sha256"]
        for it in row["input"]:
            assert sha(here.parents[1] / it["path"]) == it["sha256"]
        cap = cv2.VideoCapture(str(f), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
        assert cap.isOpened() and cap.get(3) == 1344 and cap.get(4) == 768 and cap.get(5) == 24
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()
        assert frames == 144
        stats.append(
            dict(
                take=name,
                seed=row["seed"],
                elapsed_ms=r["run_ms"],
                sha256=r["sha256"],
                model=r["workflow"]["1"]["inputs"]["unet_name"],
                frames=frames,
            )
        )
    render = {}
    for name, count in [("renderer", 337), ("second", 337), ("tire", 144), ("test-frames", 17)]:
        rr = list(map(json.loads, (logs / (name + ".jsonl")).read_text().splitlines()))
        assert len(rr) == len(set(r["sha256"] for r in rr)) == count
        if name != "test-frames":
            start = 25 if name == "tire" else 1
            assert sorted(r["frame"] for r in rr) == list(range(start, start + count))
        render[name] = dict(frames=count, worker_seconds=round(sum(r["seconds"] for r in rr), 4))
    stamps = {}
    for line in (logs / "results").read_text().splitlines():
        t, n, s = line.split()
        if s == "success":
            stamps[n]["elapsed"] = int(t) - stamps[n]["start"]
        else:
            stamps[n] = dict(start=int(t), seed=int(s))
    for p in sorted((output / "frames").glob("*.png")):
        e = stamps.setdefault(p.stem, dict(model="ImageGen", seed=None))
        e.setdefault("model", "MiniMax-H3-Image")
        with Image.open(p) as im:
            e.update(sha256=sha(p), width=im.width, height=im.height)
    stats = dict(
        generated_seconds=sum(s["frames"] for s in stats) / 24,
        worker_seconds=sum(s["elapsed_ms"] for s in stats) / 1000,
        renders=render,
        stills=stamps,
        takes=stats,
    )
    write("generation.json", stats)


def verify(name, frames, dimensions, sound):
    path = output / (name + ".mp4")
    info = json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_name,codec_type,width,height,avg_frame_rate,nb_frames,sample_rate,channels,duration:format=duration",
                "-of",
                "json",
                path,
            ]
        )
    )
    video = info["streams"][0]
    assert [video["width"], video["height"]] == dimensions and video["avg_frame_rate"] == "24/1"
    assert (
        int(video["nb_frames"]) == frames
        and abs(float(info["format"]["duration"]) - frames / 24) < 0.002
    )
    if sound:
        audio = info["streams"][1]
        assert (
            audio["channels"] == 2
            and audio["sample_rate"] == "48000"
            and abs(float(audio["duration"]) - frames / 24) < 0.002
        )
        sp.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", path, "-vn", "-f", "null", "-"],
            check=True,
        )
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    prev = None
    dup = []
    blank = []
    samples = []
    n = 0
    while True:
        ok, a = cap.read()
        if not ok:
            break
        if prev is not None and np.array_equal(prev, a):
            dup.append(n)
        small = cv2.resize(a, (192, 90), interpolation=cv2.INTER_AREA)
        if small.max() < 4:
            blank.append(n)
        if name == "film" and 904 <= n < 1024 or name == "collision" and n % 2 == 0:
            samples.append(small.astype("float32"))
        prev = a
        n += 1
    cap.release()
    assert n == frames and not dup and not blank, (name, n, dup, blank)
    info.update(bytes=path.stat().st_size, sha256=sha(path), decoded=n, duplicates=dup, black=blank)
    return info, np.array(samples)


if __name__ == "__main__":
    check_gens()
    data = {}
    samples = {}
    for n, frames, size, sound in [
        ("film", 1440, [1920, 900], True),
        ("collision", 240, [1920, 900], True),
        ("film-screen", 1440, [1280, 600], True),
        ("collision-screen", 240, [1280, 600], True),
        ("telemetry", 144, [1920, 1080], False),
        ("structure-final", 336, [1344, 768], False),
        ("tire", 144, [1344, 768], False),
    ]:
        data[n], samples[n] = verify(n, frames, size, sound)
        print(n, data[n]["decoded"], data[n]["sha256"], flush=True)
    dif = np.abs(samples["film"] - samples["collision"]).mean(axis=(1, 2, 3))
    assert len(dif) == 120 and dif[:-5].max() < 3
    data["matched_frames"] = {
        "method": "Compare film[904:1024] with collision[0:240:2] resized to 192x90 pixels. Separate end fade on last 5 pairs.",
        "count": len(dif),
        "mean_abs_difference_excluding_fade": round(float(np.mean(dif[:-5])), 4),
        "max_excluding_fade": round(float(np.max(dif[:-5])), 4),
    }
    write("delivery.json", data)

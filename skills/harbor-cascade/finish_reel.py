"""Print a single take from signed-off Cycles frames, then verify by decoding it."""

import json, os, subprocess, argparse, time
from reel import COUNT, OUT, LOG, sha, write, read, shot
import cv2
import numpy as np
from finish import grade as emulsion

cv2.setNumThreads(1)
TARGET = OUT / "cascade.mp4"


def grade(bgr, i):
    # Mild highlight compression, cool wet midtones and a warmer shoulder.
    # The parent stock includes a 16 second fade; only use its un-faded range.
    v = emulsion(bgr, i % 373).astype("f") / 255
    l = cv2.cvtColor(v, cv2.COLOR_BGR2GRAY)[:, :, None]
    sh = np.maximum(0, 1 - np.abs(l - 0.25) * 2.55)
    v += np.array([0.026, 0.014, -0.009], dtype="f") * sh
    v = v * 0.937 + l * 0.063
    v += 0.021 * np.maximum(0, 1 - np.abs(l - 0.53) * 2.1)
    if i >= COUNT - 9:
        v *= 0.5 + 0.5 * np.cos(np.pi * (i - (COUNT - 10)) / 10)
    return np.rint(np.clip(v, 0, 1) * 255).astype("uint8")


def inputs():
    locked = read(LOG / "locked.json")["sha"]
    assert sha(OUT / "locked.blend") == locked
    rows = [
        json.loads(x) for x in (OUT / "master/receipts.jsonl").read_text().splitlines()
    ]
    items = {
        r["frame"]: dict(**r, folder="master")
        for r in rows
        if r["source_sha"] == locked
        and r["width"] == 1280
        and r["spp"] == 6
        and r["shutter"] == 0.385
    }
    if (LOG / "selection.json").is_file():
        unit = read(LOG / "unit.json")
        assert unit["source"] == locked and sha(OUT / "unit.blend") == unit["sha"]
        extra = [
            json.loads(x)
            for x in (OUT / "additional/receipts.jsonl").read_text().splitlines()
        ]
        ready = {
            r["frame"]: r
            for r in extra
            if r["source_sha"] == unit["sha"]
            and r["width"] == 1280
            and r["spp"] == 6
            and r["shutter"] == 0.25
        }
        prev = 0
        for window in read(LOG / "selection.json")["windows"]:
            assert prev <= window["start"] < window["end_exclusive"] <= COUNT
            prev = window["end_exclusive"]
            for i in range(window["start"], window["end_exclusive"]):
                items[i] = dict(
                    ready[i], folder="additional", original_camera=ready[i]["camera"]
                )
                items[i]["camera"] = window["camera"]
    return items


def encode():
    t0 = time.monotonic()
    rows = inputs()
    assert sorted(rows) == list(range(COUNT))
    assert sha(OUT / "mix.wav") == read(LOG / "mix.json")["sha"]
    dest = OUT / "cascade.tmp.mp4"
    credit = "Original CG. Modified Ferrari 458 Italia by vicent091036 via Three.js https://sketchfab.com/models/57bf6cc56931426e87494f554df1dab6 | https://creativecommons.org/licenses/by/4.0/ | Map data © OpenStreetMap contributors. Tevy, Poly Haven, Freesound Beetlemuse & squareal (CC0)."
    args = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-video_size",
        "1280x576",
        "-r",
        "24",
        "-i",
        "pipe:0",
        "-i",
        str(OUT / "mix.wav"),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "15",
        "-threads",
        "4",
        "-g",
        "48",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-c:a",
        "aac",
        "-b:a",
        "256k",
        "-ar",
        "48000",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=港城追逐 · 连锁 | Cascade",
        "-metadata",
        "comment=" + credit,
        "-t",
        str(COUNT / 24),
        str(dest),
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        for i in range(COUNT):
            path = OUT / rows[i]["folder"] / f"{i:04d}.png"
            assert sha(path) == rows[i]["sha256"] and shot(i) == rows[i].get(
                "original_camera", rows[i]["camera"]
            )
            picture = cv2.imread(str(path))
            assert picture.shape == (576, 1280, 3)
            proc.stdin.write(grade(picture, i).tobytes())
        proc.stdin.close()
        assert proc.wait() == 0
    verify_stream(dest)
    os.replace(dest, TARGET)
    write(LOG / "frames.json", [rows[i] for i in range(COUNT)])
    write(
        LOG / "encode.json",
        dict(
            ffmpeg=subprocess.check_output(
                ["ffmpeg", "-version"], text=True
            ).splitlines()[0],
            cmd=args,
            sha=sha(TARGET),
            seconds=round(time.monotonic() - t0, 3),
        ),
    )


def verify_stream(src):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", "-i", str(src), "-f", "null", "-"],
        check=True,
    )
    info = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(src),
            ]
        )
    )
    video, audio = info["streams"]
    assert [
        video[k]
        for k in [
            "codec_name",
            "width",
            "height",
            "avg_frame_rate",
            "nb_frames",
            "pix_fmt",
        ]
    ] == ["h264", 1280, 576, "24/1", str(COUNT), "yuv420p"]
    assert [audio[k] for k in ["codec_name", "sample_rate", "channels"]] == [
        "aac",
        "48000",
        2,
    ]
    assert (
        max(
            abs(float(st["duration"]) - COUNT / 24)
            for st in [video, audio, info["format"]]
        )
        < 0.002
    )
    return info


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", nargs="+", type=int)
    a = ap.parse_args()
    if a.preview:
        folder = OUT / "print-test"
        folder.mkdir(exist_ok=True)
        for i in a.preview:
            img = OUT / "master" / f"{i:04d}.png"
            if img.exists():
                cv2.imwrite(str(folder / img.name), grade(cv2.imread(str(img)), i))
    else:
        encode()

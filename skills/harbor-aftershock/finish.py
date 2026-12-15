"""Finish the rendered film in display space. No synthesis of in-between frames."""

import argparse, subprocess, os, json, wave
import cv2
import numpy as np
from core import OUT, PREV, LOG, read, write, sha
from sequence import COUNT, screen

cv2.setNumThreads(2)


def grade(rgb, index):
    # A mild shoulder, alternating halation and edge falloff; keep a neutral silver car.
    h, w = rgb.shape[:2]
    y, x = np.mgrid[-1 : 1 : complex(h), -1 : 1 : complex(w)].astype("f")
    bgr = rgb.astype("f") / 255
    y709 = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    smooth = cv2.GaussianBlur(bgr, (0, 0), 1.22)
    bgr += 0.29 * (bgr - smooth)
    bgr = 0.927 * bgr + 0.073 * y709[:, :, None]
    shadows = np.clip((0.70 - y709) / 0.69, 0, 1)[:, :, None]
    grade = np.array([1.012, 1.018, 0.994], dtype="f") * bgr
    grade += (1 - shadows) * np.array(
        [-0.012, -0.006, 0.006], dtype="f"
    ) + shadows * np.array([0.029, 0.020, 0.008], dtype="f")
    grade = (grade - 0.38) * 1.039 + 0.38
    # Keep dark paint visible at quarter tones.
    grade += (
        np.float32(0.043)
        * np.maximum(0, 1 - np.abs(y709 - 0.25) * 3.4)[:, :, None]
        * shadows
    )
    grade *= np.clip(
        1.026 - 0.067 * x * x - 0.069 * y * y - 0.015 * x * x * y * y, 0.82, 1.0
    )[:, :, None]
    high = np.clip((np.max(bgr, axis=2) - 0.72) / 0.28, 0, 1)[:, :, None] * bgr
    small = cv2.resize(high, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    broad = cv2.GaussianBlur(small, (0, 0), sigmaX=6.3, sigmaY=4.5)
    core = cv2.GaussianBlur(small, (0, 0), sigmaX=1.65, sigmaY=1.45)
    glow = cv2.resize(
        broad * 0.17 + core * 0.125, (w, h), interpolation=cv2.INTER_LINEAR
    )
    # Measured highlight energy, stretched horizontally only at the brightest practical lights.
    point = np.clip((np.min(small, axis=2) - 0.74) * 4, 0, 1)
    halo = cv2.GaussianBlur(point, (0, 0), sigmaX=13, sigmaY=0.85)
    grade += glow + cv2.resize(halo, (w, h))[:, :, None] * np.array(
        [0.15, 0.11, 0.08], dtype="f"
    )

    rng = np.random.default_rng(43202 + index)
    grain = rng.standard_normal((h, w), dtype=np.float32)
    grade += grain[:, :, None] * 0.0051
    if index >= 377:
        grade *= 0.5 + 0.5 * np.cos(np.pi * (index - 376) / 8)
    return np.rint(np.clip(grade, 0, 1) * 255).astype("uint8")


def mux():
    target = OUT / "aftershock.mp4"
    temp = OUT / "aftershock.tmp.mp4"
    args = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-framerate",
        "24",
        "-start_number",
        "0",
        "-i",
        str(OUT / "grade/%04d.png"),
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
        "title=Aftershock | 港城追逐 · 余震",
        "-metadata",
        "comment=Original 3D sequence. Ferrari 458 Italia by vicent091036 via Three.js, modified cockpit, paint and wheels. https://sketchfab.com/models/57bf6cc56931426e87494f554df1dab6 | Attribution https://creativecommons.org/licenses/by/4.0/ | Map data © OpenStreetMap contributors. Tevy CC0. Poly Haven CC0.",
        "-t",
        str(COUNT / 24),
        str(temp),
    ]
    subprocess.run(args, check=True)
    os.replace(temp, target)
    print(target, sha(target))


def sound():
    sample_rate = 48000
    rng = np.random.default_rng(7039)
    src = PREV / "outputs/mix.wav"
    with wave.open(str(src), "rb") as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (
            sample_rate,
            2,
            2,
        )
        stereo = (
            np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
            .reshape(-1, 2)
            .astype("f")
            / 32768.0
        )
    assert len(stereo) == 16 * sample_rate
    effects = np.zeros_like(stereo)
    cues = []

    def place(start, x, pan, gain, name):
        i = round(start * sample_rate)
        x = x[: len(effects) - i]
        balance = np.sqrt(np.array([(1 - pan) * 0.5, (1 + pan) * 0.5], dtype="f"))
        effects[i : i + len(x)] += x[:, None] * gain * balance[None, :]
        cues.append(dict(time=round(float(start), 4), pan=pan, gain=gain, kind=name))

    def clock(duration):
        return np.arange(round(duration * sample_rate)) / sample_rate

    def env(t, rise, release):
        return np.minimum(1, t / rise) * np.minimum(1, (t[-1] - t) / release)

    starts = {
        e["vehicle"]: screen(e["time"])
        for e in read(LOG / "traffic-motion.json")["events"]
    }
    # A pair of horns and individual decelerating brake squeals, each with
    # delayed, attenuated reflections from the opposite wall.
    for key, delay, length, pitch, pan in [
        ("Approach.0.0", 0.19, 0.38, 405, -0.61),
        ("Approach.1.2", 0.52, 0.68, 341, 0.51),
        ("Approach.1.5", 2.89, 0.37, 432, 0.2),
    ]:
        t = clock(length)
        horn = np.zeros_like(t)
        for freq in [pitch, pitch * 1.213]:
            phase = (
                2 * np.pi * freq * (t + 0.0012 * (1 - np.exp(-39 * t)) - 0.009 * t * t)
            )
            horn += (
                0.39 * np.sin(phase)
                + 0.20 * np.sin(phase * 2)
                + 0.11 * np.sin(phase * 3.01)
            )
        horn *= env(t, 0.015, 0.08)
        for late, level in [(0, 0.077), (0.078, 0.024), (0.151, 0.008)]:
            place(
                starts[key] + delay + late,
                horn,
                pan if not late else -pan,
                level,
                key + "/horn",
            )
    for j, (key, pan) in enumerate(
        [
            ("Approach.0.0", -0.35),
            ("Approach.1.0", 0.42),
            ("Approach.1.2", 0.6),
            ("Approach.0.4", -0.52),
        ]
    ):
        t = clock(1.67 + 0.19 * j)
        f = 795.0 + 64 * j
        phase = np.cumsum(
            2
            * np.pi
            / sample_rate
            * (f - 106 * t + 7 * np.sin(t * 51) + rng.normal(0, 38, t.size))
        )
        x = (
            env(t, 0.17, 0.66)
            * (0.6 + 0.14 * np.sin(31 * t))
            * (
                np.sin(phase)
                + 0.48 * np.sin(2.02 * phase)
                + 0.35 * rng.normal(0, 1, t.size)
            )
        )
        place(starts[key] + 0.09 * j, x, pan, 0.032, key + "/brake")
    for pos, pan in [
        (5.73, -0.28),
        (6.04, -0.49),
        (7.76, 0.38),
        (10.13, 0.06),
        (10.92, -0.43),
        (12.79, -0.34),
    ]:
        t = clock(0.13)
        for j in range(8):
            f = rng.uniform(2340, 8200)
            a = np.sin(2 * np.pi * f * t) * np.exp(-t * rng.uniform(48, 132))
            place(
                pos + rng.exponential(0.091),
                a,
                float(np.clip(pan + rng.uniform(-0.3, 0.3), -1, 1)),
                0.041,
                "tinkle",
            )
    stereo = stereo + effects
    stereo *= 0.887 / np.max(np.abs(stereo))
    with wave.open(str(OUT / "mix.wav"), "wb") as w:
        w.setparams((2, 2, sample_rate, 0, "NONE", "not compressed"))
        w.writeframes(np.rint(stereo * 32767).astype("<i2").tobytes())
    write(
        LOG / "foley.json",
        dict(source=sha(src), seed=7039, cues=cues, sha=sha(OUT / "mix.wav")),
    )


def finish(partial=False):
    from selection import render_pickups, select

    if not partial:
        render_pickups()
    ready = select(partial)
    dest = OUT / "grade"
    dest.mkdir(exist_ok=True)
    old = dest / "receipts.jsonl"
    history = (
        {r["frame"]: r for r in map(json.loads, old.read_text().splitlines())}
        if old.exists()
        else {}
    )
    if not partial:
        assert set(ready) == set(range(COUNT))
    for i, item in sorted(ready.items()):
        p = OUT / item["folder"] / f"{i:04d}.png"
        target = dest / p.name
        assert sha(p) == item["sha256"]
        record = dict(frame=i, script=sha(__file__), source=item["sha256"])
        if (
            i in history
            and target.exists()
            and all(history[i][k] == v for k, v in record.items())
            and sha(target) == history[i]["sha"]
        ):
            continue
        frame = cv2.imread(str(p))
        assert frame.shape == (576, 1280, 3)
        out = grade(frame, i)
        assert cv2.imwrite(str(target), out, [cv2.IMWRITE_PNG_COMPRESSION, 2])
        record["sha"] = sha(target)
        with old.open("a") as log:
            print(json.dumps(record), file=log)
    if not partial:
        sound()
        mux()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--partial", action="store_true")
    p.add_argument("--sound", action="store_true")
    args = p.parse_args()
    if args.sound:
        sound()
    else:
        finish(args.partial)

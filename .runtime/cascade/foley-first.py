"""Score and transient mix for the cascade. Physical contacts use the same clock as the cut."""

from reel import COUNT, Take, frame, OUT, LOG, sha, write, ROOT
import numpy as np
from score import RATE, Score, validate, write_wave
from sound_mix import SOURCES, stereo


def cue_sheet(take):
    events = []

    def add(t, kind, gain, pan, **details):
        events.append(
            dict(
                time=round(t, 5),
                kind=kind,
                gain=round(gain, 4),
                pan=round(pan, 4),
                **details,
            )
        )

    for s, k, g, p in [
        (0.17, "engine", 0.84, 0.28),
        (1.18, "pass", 0.69, -0.37),
        (2.31, "engine", 0.97, -0.3),
        (3.87, "brake", 0.9, 0.31),
        (4.5, "pass", 0.73, -0.37),
        (7.09, "brake", 0.62, 0.18),
        (12.95, "pass", 0.73, 0.5),
        (13.28, "engine", 0.62, 0.39),
        (13.84, "brake", 0.75, -0.38),
        (14.64, "pass", 0.59, -0.41),
        (16.34, "brake", 0.45, 0.1),
        (17.7, "engine", 1.08, 0.2),
        (18.64, "pass", 0.94, -0.5),
        (19.45, "end", 1, 0),
    ]:
        add(s, k, g, p)
    last = -1
    for i, e in enumerate(take.events):
        if e["impulse"] < 2100:
            continue
        t = frame(e["at"]) / 24
        if t < last + 0.069:
            continue
        last = t
        road = "road" in e["pair"]
        pan = np.clip((e["point"][0] - 0.85) * 0.149, -0.65, 0.59)
        strength = min(1.3, 0.43 + np.sqrt(e["impulse"] / 55000) * 0.8)
        if t >= 17.58:
            strength *= 0.37
        add(
            t,
            "scrape" if road else "hit",
            strength,
            pan,
            pair=e["pair"],
            impulse_ns=round(e["impulse"]),
            physics_s=e["at"],
        )
        add(t + 0.043, "roll" if road else "glass", strength * 0.58, -0.63 * pan)
    return dict(
        duration=COUNT / 24, seed=261215, events=sorted(events, key=lambda e: e["time"])
    )


def main():
    raw = cue_sheet(Take())
    write(LOG / "timeline.json", raw)
    duration, seed, events = validate(raw)
    composer = Score(duration, seed)
    composer.beds()
    for e in events:
        composer.event(e["kind"], e["time"], e["pan"], e["gain"])
    bed, levels = composer.master(duration - 0.55)
    write_wave(OUT / "score.wav", bed)
    catalog = {}
    tracks = {}
    for name, (creator, title, source, url, sig) in SOURCES.items():
        src = ROOT / ".runtime/impact/sound" / (name + ".mp3")
        assert sha(src) == sig
        tracks[name] = stereo(src)
        catalog[name] = dict(
            artist=creator, title=title, link=source, license="CC0 1.0", sha256=sig
        )
    t = np.arange(len(bed)) / RATE
    amb = np.zeros_like(bed)
    stamps = []

    def add(src, at, ref, rate, length, gain, left, right, fade=0.11):
        wave = tracks[src]
        start = at - ref / rate
        pos = (t - start) * RATE * rate
        use = (pos >= 0) & (pos < len(wave) - 1) & (t - start < length)
        q = pos[use]
        i = q.astype(int)
        data = wave[i] + (q - i)[:, None] * (wave[i + 1] - wave[i])
        u = (t[use] - start) / length
        fade_in = np.clip(np.minimum(u, 1 - u) * length / fade, 0, 1)
        side = np.linspace(left, right, len(q))
        amb[use] += (
            data
            * (fade_in * gain)[:, None]
            * np.sqrt(np.stack([1 - side, 1 + side], 1))
        )
        stamps.append(
            dict(
                name=src,
                transient=at,
                ref=ref,
                speed=rate,
                length=length,
                gain=gain,
                pan=[left, right],
            )
        )

    for entry in [
        (1.17, 0.935, 1.08, 3.64, 0.52, -0.45, 0.45),
        (3.18, 0.935, 0.79, 3.72, 0.57, 0.42, -0.48),
        (4.59, 1.42, 1.19, 2.04, 0.34, -0.44, 0.27),
        (13.37, 0.935, 0.94, 2.06, 0.38, 0.55, -0.38),
        (14.95, 1.28, 1.11, 1.76, 0.29, -0.45, 0.32),
        (18.29, 0.935, 1.18, 2.7, 0.65, -0.46, 0.66),
    ]:
        add("rev", *entry, fade=0.18)
    last = -1
    for j, e in enumerate(raw["events"]):
        if e["kind"] not in ("hit", "scrape") or e["time"] < last + 0.244:
            continue
        if e["impulse_ns"] < 5000:
            continue
        speed = (0.82, 1.08, 0.74, 1.17, 0.91, 1.32, 0.69)[j % 7]
        last = e["time"]
        volume = 0.57 * e["gain"] * (0.82 if last >= 14 else 1)
        add(
            "crash",
            last,
            0.4402,
            speed,
            1.64 if last > 13.5 else 2.21,
            volume,
            e["pan"],
            e["pan"] * -0.23,
            0.085,
        )
    layer = amb.copy()
    for dt, g in [(0.047, 0.136), (0.082, 0.102), (0.136, 0.073), (0.211, 0.036)]:
        k = round(RATE * dt)
        layer[k:] += amb[:-k, ::-1] * g
    fader = np.interp(
        t,
        [0, 4.55, 5.6, 5.74, 11.4, 13.65, 14.2, 15.5, 16.8, 17.59, 18.72, 19.5, 20],
        [0.64, 0.73, 0.48, 0.82, 0.73, 0.59, 0.76, 0.8, 0.71, 0.48, 0.63, 0.68, 0.35],
    )
    mix = 0.872 * np.tanh(1.24 * (bed * fader[:, None] + layer))
    mix *= np.interp(t, [0, 0.063, 19.45, 19.976, 20], [0.12, 1, 1, 0, 0])[:, None]
    assert len(mix) == RATE * 20 and np.isfinite(mix).all()
    write_wave(OUT / "mix.wav", mix)
    report = dict(
        sources=catalog,
        seed=seed,
        rate=RATE,
        samples=len(mix),
        peak=float(np.abs(mix).max()),
        rms=float(np.mean(mix**2) ** 0.5),
        stems=stamps,
        score=levels,
        sha=sha(OUT / "mix.wav"),
    )
    write(LOG / "mix.json", report)
    print(report["samples"], report["peak"], report["rms"], len(stamps))


if __name__ == "__main__":
    main()

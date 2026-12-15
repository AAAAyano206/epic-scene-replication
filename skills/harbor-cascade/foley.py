"""Score and transient mix for the cascade. Physical contacts use the same clock as the cut."""

from reel import COUNT, Take, frame, OUT, LOG, sha, write, ROOT
import numpy as np
from score import RATE, Score, validate, write_wave, envelope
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


def tension(t):
    """Muted string ostinato and low drum, with a drop under the roll."""
    comp = Score(20, 31945)
    beat = 60.0 / 96
    for b in range(64):
        bar, pulse = divmod(b, 8)
        start = b * beat / 2
        pitch = [73.42, 65.41, 55.0, 61.735][bar % 4]
        if b in (17, 18, 29, 30, 31, 32, 33, 49, 50, 63):
            continue
        # Vary the bow pressure and the release between strokes.
        dur = 0.31 if pulse in (0, 3, 6) else 0.208
        n = round(dur * RATE)
        u = np.arange(n) / RATE
        phrase = [1, 1.5, 2, 1.5, 1, 2, 2.4, 1.5][pulse]
        f = pitch * phrase * (1 + 0.008 * np.exp(-u * 61) + 0.0023 * np.sin(33 * u))
        shape = envelope(n, 0.021, 0.154)
        for side, off in [(-0.59, 0.995), (0.51, 1.004)]:
            bow = comp.tone(
                dur,
                f * off,
                (
                    (1, 1.0, 0),
                    (2, 0.74, 0.8),
                    (3, 0.61, 0.4),
                    (4, 0.32, 0.14),
                    (5, 0.26, 0.7),
                    (8, 0.13, 0.95),
                ),
            )
            bow += 0.11 * comp.noise(n, 135, 2450, -0.06)
            comp.add(bow * shape, start, 0.048 if pulse in (0, 3, 6) else 0.031, side)
        if pulse in (0, 3, 6):
            n = int(0.46 * RATE)
            u = np.arange(n) / RATE
            hit = comp.tone(
                0.46,
                46 + 74 * np.exp(-28 * u),
                ((1, 1.0, 0), (2, 0.31, 0.2), (3, 0.11, 0.4)),
            )
            hit += comp.noise(n, 44, 1230, -0.47) * 0.26
            comp.add(
                hit * np.exp(-9 * u) * envelope(n, 0.003, 0.1),
                start,
                0.214 if pulse == 0 else 0.117,
                0.03,
            )
    return (
        comp.mix
        * np.interp(
            t,
            [
                0,
                1.25,
                4.7,
                5.78,
                6.5,
                8.95,
                9.27,
                10.72,
                12.83,
                14.1,
                17.3,
                17.66,
                18.95,
                19.7,
                20,
            ],
            [
                0.34,
                0.79,
                0.82,
                0.25,
                0.69,
                0.82,
                0.11,
                0.16,
                0.91,
                0.7,
                0.42,
                0.79,
                0.86,
                0.46,
                0.1,
            ],
        )[:, None]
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

    def add(src, at, ref, rate, length, gain, left, right, fade=0.11, offset=0.0):
        wave = tracks[src]
        start = at - ref / rate
        pos = ((t - start) * rate + offset) * RATE
        use = (t >= start) & (pos >= 0) & (pos < len(wave) - 1) & (t - start < length)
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
                source_offset=offset,
                pan=[left, right],
            )
        )

    for entry in [
        (0, 0.0, 0.92, 2.21, 0.65, -0.15, 0.36, 4.13),
        (0.76, 0.0, 1.06, 1.88, 0.375, -0.5, 0.37, 1.95),
        (2.14, 0.0, 0.725, 2.91, 0.64, 0.41, -0.44, 3.41),
        (3.41, 0.0, 0.86, 1.53, 0.295, -0.63, 0.27, 0.38),
        (4.46, 0.0, 1.32, 1.45, 0.27, -0.54, 0.23, 2.17),
        (6.64, 0.0, 0.82, 1.08, 0.215, 0.29, -0.4, 2.18),
        (12.59, 0.0, 0.865, 2.1, 0.55, 0.48, -0.23, 4.36),
        (13.69, 0.0, 1.13, 1.17, 0.27, -0.46, 0.48, 2.29),
        (17.39, 0.0, 1.25, 2.55, 0.405, -0.55, 0.74, 2.00),
    ]:
        add("rev", *entry[:-1], fade=0.205, offset=entry[-1])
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
    # Keep the crunch, but move the continuous tyre hiss behind the music.
    freq = np.fft.rfftfreq(len(bed), 1 / RATE)
    low = 0.53 + 0.47 / (1 + (freq / 1090.0) ** 2)
    calm = np.fft.irfft(np.fft.rfft(bed, axis=0) * low[:, None], n=len(bed), axis=0)
    blows = [e["time"] for e in events if e["kind"] in ("scrape", "hit", "glass")]
    attack = np.maximum.reduce([np.exp(-np.abs(t - at) / 0.236) for at in blows])
    bed = calm + (bed - calm) * attack[:, None]
    pulse = tension(t)
    write_wave(OUT / "strings.wav", pulse)
    mix = 0.905 * np.tanh(1.44 * (bed * fader[:, None] + layer + pulse))
    mix *= np.interp(t, [0, 0.063, 19.45, 19.976, 20], [0.12, 1, 1, 0, 0])[:, None]
    assert len(mix) == RATE * 20 and np.isfinite(mix).all()
    write_wave(OUT / "mix.wav", mix)
    report = dict(
        sources=catalog,
        strings_seed=31945,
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

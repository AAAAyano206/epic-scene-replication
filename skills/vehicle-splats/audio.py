"""Original two sequences with separate collision cues. Use recorded CC0 stems."""

from field import ROOT, O, L, log, sha
import numpy as np
import sys

sys.path.append(str(ROOT / "skills/harbor-impact"))
from score import Score, RATE, write_wave
from sound_mix import SOURCES, stereo
from scipy.signal import butter, sosfilt


def mix(name, duration, impact, second):
    src = {}
    files = {}
    for key, (creator, title, url, _, sig) in SOURCES.items():
        path = ROOT / ".runtime/impact/sound" / (key + ".mp3")
        assert sha(path) == sig
        src[key] = stereo(path)
        files[key] = [creator, title, url, sig]
    score = Score(duration, 77428)
    score.beds()
    cues = [
        ("engine", 0.16, -0.26, 0.75),
        ("pass", impact - 0.74, 0.36, 0.62),
        ("brake", impact - 0.59, 0.26, 0.54),
        ("hit", impact, 0.18, 1),
        ("glass", impact + 0.1, -0.29, 0.81),
        ("scrape", second, -0.24, 0.86),
        ("roll", second + 0.035, 0.4, 0.76),
        ("glass", second + 0.12, 0.51, 0.6),
    ]
    if name == "arcade":
        cues.extend(
            [
                ("hit", second, 0.21, 1.05),
                ("pass", second - 0.35, -0.41, 0.79),
                ("glass", 4.62, -0.15, 0.52),
                ("scrape", 4.76, -0.14, 0.74),
                ("roll", 5.68, 0.19, 0.52),
                ("hit", 7.24, 0.05, 0.73),
                ("scrape", 7.258, 0.18, 0.85),
                ("glass", 7.31, 0.31, 0.46),
            ]
        )
    else:
        cues.extend([("scrape", 5.86, 0.54, 0.41), ("glass", 5.97, -0.55, 0.43)])
    for cue in cues:
        score.event(*cue)
    bed, levels = score.master(duration - 0.4)
    t = np.arange(len(bed)) / RATE
    cue = impact - 0.49
    stems = [
        ("rev", -0.03, 3.12, 0.9, 1.21, 0.61),
        ("rev", max(0, cue - 1.4), 1.8, 1.055, 1.82, 0.48),
        ("crash", impact - 0.4402 / 0.85, 0, 0.85, 2.56, 0.78),
        ("crash", second - 0.4402 / 0.67, 0, 0.67, 1.86, 0.52),
    ]
    if name == "arcade":
        stems.append(("rev", 1.54, 0.44, 0.88, 1.2, 0.38))
    track = np.zeros_like(bed)
    for key, at, ofs, spd, length, gain in stems:
        q = (t - at) * spd + ofs
        fade = np.clip(np.minimum(t - at, at + length - t) * 12, 0, 1)
        for ch in (0, 1):
            track[:, ch] += (
                gain
                * fade
                * np.interp(
                    q * RATE, np.arange(len(src[key])), src[key][:, ch], left=0, right=0
                )
            )
    for gap, gain in [(0.06, 0.099), (0.137, 0.064), (0.246, 0.035)]:
        n = int(RATE * gap)
        track[n:] += gain * track[:-n, ::-1]
    low = sosfilt(butter(2, 3250, fs=RATE, output="sos"), bed, axis=0)
    amp = np.interp(
        t,
        [
            0,
            impact - 0.58,
            impact - 0.09,
            impact + 0.017,
            impact + 0.37,
            duration - 0.44,
            duration,
        ],
        [0.67, 0.9, 0.31, 0.91, 0.71, 0.58, 0.38],
    )
    bass = (
        np.sin(2 * np.pi * (38.2 * t + 21 * t**0.63))
        * 0.15
        * np.exp(-np.abs(t - impact) * 3.27)
    )
    mix = (
        np.tanh(
            1.54 * (track + (0.55 * low + 0.45 * bed) * amp[:, None] + bass[:, None])
        )
        * 0.876
    )
    mix *= np.interp(t, [0, 0.052, duration - 0.38, duration], [0, 1, 1, 0])[:, None]
    dest = O / f"{name}.wav"
    write_wave(dest, mix)
    log(
        L / f"{name}-audio.json",
        dict(
            files=files,
            seed=77428,
            rate=RATE,
            samples=len(mix),
            score=cues,
            stems=stems,
            peak=float(np.max(abs(mix))),
            sha256=sha(dest),
        ),
    )


if __name__ == "__main__":
    mix("breakwater", 7.0, 3.0, 3.54)
    mix("arcade", 8.0, 0.79, 2.58)

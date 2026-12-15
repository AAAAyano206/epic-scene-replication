"""Blend two CC0 recordings under the original score and match the principal transients."""

from pathlib import Path
import json, subprocess, hashlib
import numpy as np
from sequence import OUT, TMP, LOG
from score import RATE, write_wave

SOURCES = {
    "rev": (
        "Beetlemuse",
        "Car Go Fast!",
        "https://freesound.org/people/Beetlemuse/sounds/678961/",
        "https://cdn.freesound.org/previews/678/678961_10334845-hq.mp3",
        "057e4a3990606ea5bda7302f2ae5f0f05c15b4276c2fe0910c26b3f26df744ea",
    ),
    "crash": (
        "squareal",
        "Car Crash",
        "https://freesound.org/people/squareal/sounds/237375/",
        "https://cdn.freesound.org/previews/237/237375_1502374-hq.mp3",
        "6587ffc83281ecea17bf41a37e461c93d73424b478759e78dad35d71310823da",
    ),
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stereo(path):
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-ar",
        str(RATE),
        "-ac",
        "2",
        "-f",
        "f32le",
        "-",
    ]
    return np.frombuffer(subprocess.check_output(command), dtype="<f4").reshape(-1, 2)


def main():
    catalog = {}
    tracks = {}
    for key, (creator, title, src, mp3, sig) in SOURCES.items():
        p = TMP / "sound" / (key + ".mp3")
        p.parent.mkdir(exist_ok=True, parents=True)
        if not p.exists():
            subprocess.run(
                ["curl", "--max-time", "35", "-fsSL", mp3, "-o", str(p)], check=True
            )
        assert sha(p) == sig
        tracks[key] = stereo(p)
        catalog[key] = dict(
            creator=creator,
            title=title,
            page=src,
            audio=mp3,
            license="CC0 1.0",
            sha256=sig,
            seconds=len(tracks[key]) / RATE,
        )
    bed = stereo(OUT / "score.wav").astype("d")
    time = np.arange(len(bed)) / RATE
    # Space for the real engine and the midrange rattle in the bodywork.
    fader = np.interp(
        time,
        [
            0,
            1.24,
            2.5,
            4.65,
            5.55,
            5.72,
            6.25,
            7.5,
            7.73,
            8.5,
            10.1,
            13,
            14.55,
            14.62,
            16,
        ],
        [
            0.63,
            0.57,
            0.65,
            0.72,
            0.49,
            0.81,
            0.71,
            0.56,
            0.75,
            0.71,
            0.75,
            0.74,
            0.49,
            0.56,
            0.58,
        ],
    )
    mix = bed * fader[:, None]
    stamps = []

    def insert(signal, at, ref, speed, dur, gain, pan1, pan2, fade=0.12):
        audio = tracks[signal]
        starts = at - ref / speed
        pos = (time - starts) * RATE * speed
        use = (pos >= 0) & (pos < len(audio) - 1) & (time - starts < dur)
        p = pos[use]
        u = (time[use] - starts) / dur
        panel = np.linspace(pan1, pan2, len(p))
        scale = np.clip(np.minimum(u, 0.999 - u) * dur / fade, 0, 1)
        i = p.astype(int)
        k = (p - i)[:, None]
        data = audio[i] * (1 - k) + audio[i + 1] * k
        mix[use] += (
            data
            * (scale * gain)[:, None]
            * np.sqrt(np.stack([1 - panel, 1 + panel], 1))
        )
        stamps.append(
            dict(
                source=signal,
                at=at,
                source_ref=ref,
                rate=speed,
                duration=dur,
                gain=gain,
                pans=[pan1, pan2],
            )
        )

    insert("rev", 1.16, 0.935, 1.08, 3.68, 0.56, -0.48, 0.35, 0.22)
    insert("rev", 3.18, 0.935, 0.78, 3.73, 0.55, 0.42, -0.46, 0.24)
    insert("rev", 4.55, 1.42, 1.21, 2.08, 0.35, -0.45, 0.18, 0.18)
    insert("rev", 15.51, 0.935, 1.14, 1.94, 0.64, -0.44, 0.62, 0.15)
    hits = [
        e
        for e in json.loads((LOG / "timeline.json").read_text())["events"]
        if e["kind"] == "hit"
    ]
    for e, rate, gain, duration in zip(
        hits[:4],
        [0.74, 1.04, 0.87, 1.28],
        [0.68, 0.51, 0.76, 0.26],
        [2.29, 2.12, 2.29, 1.38],
    ):
        insert(
            "crash",
            e["time"],
            0.4402,
            rate,
            duration,
            gain,
            e["pan"],
            e["pan"] * 0.44,
            0.09,
        )
    for t, g, r in [(10.109, 0.43, 0.69), (10.892, 0.24, 1.18), (12.795, 0.43, 0.78)]:
        insert("crash", t, 0.4402, r, 1.83, g, -0.29, 0.15, 0.105)
    mix *= np.interp(time, [0, 0.068, 15.61, 15.99, 16], [0.1, 1, 1, 0, 0])[:, None]
    # Quiet facade reflections of only the effects layer.
    ext = mix - bed * fader[:, None]
    for dt, gain in [(0.047, 0.145), (0.082, 0.093), (0.133, 0.064)]:
        n = round(RATE * dt)
        mix[n:] += ext[:-n, ::-1] * gain
    mix = 0.865 * np.tanh(mix * 1.27)
    out = OUT / "mix.wav"
    write_wave(out, mix)
    audit = dict(
        sources=catalog,
        stems=stamps,
        master=sha(out),
        samples=len(mix),
        sample_rate=RATE,
        peak=float(np.max(abs(mix))),
        rms=float(np.sqrt(np.mean(mix**2))),
        clipped=int(np.sum(np.abs(mix) >= 1)),
    )
    (LOG / "mix.json").write_text(json.dumps(audit, indent=2))
    print(audit["peak"], audit["rms"], audit["clipped"], audit["samples"])


if __name__ == "__main__":
    main()

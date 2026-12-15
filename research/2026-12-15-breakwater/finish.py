"""Conform the native H3 shots. Only one source video is decoded at a time."""

from pathlib import Path
import hashlib, json, os, subprocess as sp, sys, time, wave

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "outputs"
TEMP = ROOT / ".runtime/breakwater/finish"
TEMP.mkdir(parents=True, exist_ok=True)
OLD = HERE.parent / "2026-12-14-quayside"
EDL = json.loads((HERE / "edit.json").read_text())
AUDIO = HERE / "audio"
FPS = 24
START = time.monotonic()
ENV = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
FF = [
    "ffmpeg",
    "-hide_banner",
    "-loglevel",
    "error",
    "-nostdin",
    "-y",
    "-filter_threads",
    "2",
    "-threads",
    "2",
]


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(*args, **kw):
    return sp.run([*FF, *args], check=True, **kw)


def media(name):
    if name.startswith("old-"):
        asset = OLD / "outputs" / (name[4:] + ".mp4")
        expected = json.loads((OLD / "logs" / (name[4:] + ".json")).read_text())["sha256"]
    else:
        asset = OUT / "takes" / (name + ".mp4")
        if name == "interlock-wheel":
            expected = json.loads((HERE / "wheels/receipt.json").read_text())["output_sha256"]
        else:
            expected = json.loads((HERE / "logs" / (name + ".json")).read_text())["sha256"]
    assert sha(asset) == expected, name
    return asset, expected


def grade(name):
    # Match the cooler/daylight second unit into the burnished waterfront.
    exterior = {
        "cutoff",
        "interlock-wheel",
        "buckle",
        "junction",
        "wild",
        "load",
        "brake",
        "aftermath",
        "lastlight",
        "witness",
    }
    if name in exterior:
        return "eq=brightness=-0.030:contrast=1.015:saturation=0.864,colorbalance=rm=0.025:bm=-0.030:rh=0.03:bh=-0.057:pl=1"
    if name in {"glass", "throttle", "tread"}:
        return "eq=brightness=0.008:contrast=0.982:saturation=0.866"
    return "eq=brightness=-0.002:contrast=1.006:saturation=0.917"


def render(slow=False):
    sub = "collision" if slow else "film"
    source = TEMP / (sub + "-source.wav")
    picture = TEMP / (sub + "-picture.mp4")
    sourcecuts = [(i, c) for i, c in enumerate(EDL) if not slow or 15 <= i <= 19]
    total = sum(c[2] * (c[3] if slow else 1) for i, c in sourcecuts)
    assert slow or total == 1440
    tail = 10 if slow else 24
    chain = (
        "scale=1920:900:flags=lanczos+accurate_rnd,setsar=1,"
        "colorbalance=rs=-0.015:gs=0.004:bs=0.022:rm=0.004:bm=-0.008:pl=1,"
        "format=yuv420p,unsharp=5:5:0.19:3:3:0,noise=c0s=2:c0f=t+u:c0_seed=651,"
        f"fade=t=out:start_frame={total - tail}:nb_frames={tail},format=yuv420p"
    )
    timeline = []
    cursor = 0
    encoder = sp.Popen(
        [
            *FF,
            "-f",
            "rawvideo",
            "-pixel_format",
            "yuv420p",
            "-video_size",
            "1344x630",
            "-framerate",
            "24",
            "-i",
            "pipe:0",
            "-vf",
            chain,
            "-an",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-preset",
            "fast",
            "-crf",
            "14",
            "-pix_fmt",
            "yuv420p",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-map_metadata",
            "-1",
            picture,
        ],
        stdin=sp.PIPE,
    )
    try:
        with wave.open(str(source), "wb") as wav:
            wav.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
            for i, row in sourcecuts:
                name, first, length, step, top, gain, *zoom = row
                asset, digest = media(name)
                last = first + length * step
                if slow:
                    length *= step
                    step = 1
                width = zoom[0] if zoom else 1344
                h = round(width * 630 / 1344)
                assert 0 <= top <= 768 - h and top % 2 == 0 and last <= 144 and h % 2 == 0, row
                print(sub, i, name, "at", cursor, flush=True)
                f = f"trim=start_frame={first}:end_frame={last},"
                if step > 1:
                    f += f"select='not(mod(n,{step}))',"
                f += f"settb=1/24,setpts=N,crop={width}:{h}:{(1344 - width) // 2}:{top},"
                if zoom:
                    f += "scale=1344:630:flags=lanczos,"
                f += grade(name) + ",format=yuv420p"
                run(
                    "-i",
                    asset,
                    "-an",
                    "-vf",
                    f,
                    "-fps_mode",
                    "passthrough",
                    "-pix_fmt",
                    "yuv420p",
                    "-f",
                    "rawvideo",
                    "-threads",
                    "1",
                    "pipe:1",
                    stdout=encoder.stdin,
                )
                samples = length * 2000
                af = (
                    f"aresample=48000,atrim=start_sample={first * 2000}:end_sample={last * 2000},"
                    f"asetpts=PTS-STARTPTS,atempo={step},apad,atrim=end_sample={samples},"
                    f"volume={gain}dB,afade=t=in:ns=1100,afade=t=out:ss={samples - 1500}:ns=1500"
                )
                sound = run(
                    "-i",
                    asset,
                    "-vn",
                    "-af",
                    af,
                    "-ac",
                    "2",
                    "-ar",
                    "48000",
                    "-f",
                    "s16le",
                    "pipe:1",
                    stdout=sp.PIPE,
                ).stdout
                assert len(sound) == samples * 4, (name, len(sound))
                wav.writeframesraw(sound)
                timeline.append(
                    dict(
                        index=i,
                        take=name,
                        path=str(asset.relative_to(ROOT)),
                        sha256=digest,
                        source_first=first,
                        source_last=last - step,
                        step=step,
                        top=top,
                        width=width,
                        in_frame=cursor,
                        frames=length,
                        in_seconds=round(cursor / FPS, 4),
                        gain=gain,
                    )
                )
                cursor += length
    finally:
        encoder.stdin.close()
        status = encoder.wait()
    assert not status
    assert cursor == total
    (HERE / "logs" / (sub + "-edit.json")).write_text(json.dumps(timeline, indent=2) + "\n")
    frames = int(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=nb_frames",
                "-of",
                "csv=p=0",
                picture,
            ]
        )
    )
    assert frames == total, (frames, total)


def mux(sub, audio):
    picture = TEMP / (sub + "-picture.mp4")
    target = OUT / (sub + ".mp4")
    title = "破浪 · " + ("防波堤追逐" if sub == "film" else "冲击瞬间")
    run(
        "-i",
        picture,
        "-i",
        audio,
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-af",
        ("afade=t=out:st=57.45:d=2.55" if sub == "film" else "afade=t=out:st=9.54:d=0.46"),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "320k",
        "-movflags",
        "+faststart",
        "-map_metadata",
        "-1",
        "-metadata",
        "title=" + title,
        target,
    )
    print(target, sha(target))


def score():
    sp.run(
        [sys.executable, AUDIO / "mix.py", "--source", TEMP / "film-source.wav", "--output-dir", TEMP],
        env=ENV,
        check=True,
        stdout=sp.DEVNULL,
    )
    (HERE / "logs" / "audio.json").write_bytes((TEMP / "audio-receipt.json").read_bytes())
    mux("film", TEMP / "breakwater-mix.wav")
    # Mix the corresponding full-rate sound slices below the slowed crash transients.
    run(
        "-i",
        TEMP / "breakwater-collision-slow.wav",
        "-i",
        TEMP / "collision-source.wav",
        "-filter_complex",
        "[1:a]volume=-6dB,afade=t=out:st=9.4:d=0.58[fx];[0:a][fx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.82:attack=4:release=80:level=false:latency=true[a]",
        "-map",
        "[a]",
        "-ar",
        "48000",
        "-c:a",
        "pcm_s24le",
        TEMP / "impact-sound.wav",
    )
    mux("collision", TEMP / "impact-sound.wav")


if __name__ == "__main__":
    task = sys.argv[1] if len(sys.argv) > 1 else "all"
    if task in ("film", "all"):
        render()
    if task in ("collision", "all"):
        render(True)
    if task in ("sound", "all"):
        score()
    print("seconds", round(time.monotonic() - START, 2))

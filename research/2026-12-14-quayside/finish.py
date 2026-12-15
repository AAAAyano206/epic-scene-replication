"""Conform original H3 takes at 24 fps. Media stay local in outputs/."""
import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys
import time

ROOT = Path(__file__).resolve().parent
O = ROOT / "outputs"
L = ROOT / "logs"
# Name, first frame inclusive, edit length, cadence, crop top, production sound gain.
# Each row selects actual generated frames. No still holds or interpolated images.
CUT = [
    ("quay",        0, 110, 1, 92, -5),
    ("shift",      10,  23, 1, 50, 10),
    ("pursuit",    10,  59, 1, 56, -4),
    ("overtake",   34,  75, 1, 78, -5),
    ("collision",   1, 106, 1, 48, -5),
    ("glass",       2,  20, 2, 68, -7),
    ("swerve",      0,  17, 1, 62, -8),
    ("recoil",      0,  32, 2, 46, -5),
    ("scrape",      8,  57, 1, 74, -5),
    ("bus-hit",     4,  46, 2, 40, -4),
    ("departure",   0, 127, 1, 40, -5),
]
FPS = 24


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args):
    sp.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *args], check=True)


def render():
    started = time.monotonic()
    inputs, graph, timeline = [], [], []
    cursor = 0
    for i, (take, start, length, step, y, db) in enumerate(CUT):
        src = O / (take + ".mp4")
        receipt = json.loads((L / (take + ".json")).read_text())
        if sha(src) != receipt["sha256"]:
            raise ValueError("Take changed: " + take)
        stop = start + length * step
        assert step in (1, 2) and 0 <= start < stop <= 144 and 0 <= y <= 96 and not y % 2
        inputs += ["-i", str(src)]
        thin = "select='not(mod(n,2))'," if step == 2 else ""
        graph.append(
            f"[{i}:v]trim=start_frame={start}:end_frame={stop},{thin}"
            f"settb=1/24,setpts=N,crop=1344:672:0:{y},setsar=1[v{i}]"
        )
        samples = 2000 * length
        graph.append(
            f"[{i}:a]aresample=48000,atrim=start_sample={start*2000}:end_sample={stop*2000},"
            f"asetpts=PTS-STARTPTS,atempo={step},apad,atrim=end_sample={samples},"
            f"volume={db}dB,afade=t=in:ns=800,afade=t=out:ss={samples-1100}:ns=1100[a{i}]"
        )
        timeline.append(dict(take=take, source_first=start, source_last=stop-step,
                             source_step=step, record_in=cursor, frames=length, top=y, gain_db=db))
        cursor += length
    assert cursor == 672
    graph.append(''.join(f"[v{i}][a{i}]" for i in range(len(CUT))) +
                 f"concat=n={len(CUT)}:v=1:a=1[v][a]")
    graph.append(
        "[v]settb=1/24,setpts=N,scale=1920:960:flags=lanczos+accurate_rnd,"
        "eq=contrast=1.012:saturation=0.948:brightness=-0.003,"
        "unsharp=5:5:0.21:3:3:0,noise=c0s=2:c0f=t+u:c0_seed=2731,"
        f"fade=out:start_frame={cursor-18}:nb_frames=17,format=yuv420p[out]"
    )
    picture, sound = O / "picture.mp4", O / "source-aligned.wav"
    run(*inputs, "-filter_complex_threads", "4", "-filter_complex", ";".join(graph),
        "-map", "[out]", "-r", "24", "-fps_mode", "cfr",
        "-c:v", "libx264", "-preset", "fast", "-threads", "6", "-crf", "14",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-map_metadata", "-1", picture, "-map", "[a]", "-ar", "48000",
        "-ac", "2", "-c:a", "pcm_s16le", sound)
    point = {r["take"]:r["record_in"] for r in timeline}
    cues = dict(impact=point['collision']+27, second=point['recoil']+3,
                bus=point['bus-hit']+4, escape=point['departure'], gear=point['shift']+13)
    mix = O / "final-mix.wav"
    sp.run([sys.executable, ROOT/"mix.py", "--source", sound, "--output", mix,
            "--receipt", L/"mix.json", *(v for k, f in cues.items() for v in ("--"+k, str(f/FPS)))],
           check=True, stdout=sp.DEVNULL)
    master = O / "quayside.mp4"
    run("-i", picture, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", "-map_metadata", "-1",
        "-metadata", "title=雨港追逐 · Quayside", master)
    run("-i", master, "-map", "0:v", "-map", "0:a", "-vf", "scale=1344:672:flags=lanczos",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "slow",
        "-threads", "6", "-c:a", "copy", "-movflags", "+faststart", O/"quayside-screen.mp4")
    info = dict(cuts=timeline, events_at_frame=cues, duration=cursor/FPS, fps=FPS,
                frames=cursor, sha256=sha(master), bytes=master.stat().st_size,
                finish_seconds=round(time.monotonic()-started, 3))
    (L / "cut.json").write_text(json.dumps(info, ensure_ascii=False, indent=2)+"\n")
    print(master, info["sha256"], info["finish_seconds"])


if __name__ == "__main__":
    render()

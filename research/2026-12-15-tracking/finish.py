"""Conform the native 120 Hz frames into 60 Hz picture and 30 Hz quarter speed."""

import hashlib
import json
import subprocess as sp
import time
from pathlib import Path

P = Path(__file__).resolve().parent
O = P / "outputs"
L = P / "logs"
F = O / "master"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def records():
    d = {}
    for j in sorted(F.glob("receipt-*.jsonl")):
        for line in j.read_text().splitlines():
            a = json.loads(line)
            assert a["index"] not in d
            d[a["index"]] = a
    sig = sha(O / "tracking.blend")
    assert sorted(d) == list(range(480)), len(d)
    for i, a in d.items():
        assert (
            a["sha256"] == sha(F / f"{i:04}.png")
            and a["scene"] == sig
            and a["spp"] == 56
            and a["width"] == 1920
        )
    (L / "frames.jsonl").write_text(
        "".join(json.dumps(d[i]) + "\n" for i in range(480))
    )
    return round(sum(a["seconds"] for a in d.values()), 3)


def ff(*args):
    sp.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *args], check=True)


def probe(path):
    q = sp.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_name,codec_type,width,height,avg_frame_rate,duration,nb_frames,sample_rate,channels",
            "-of",
            "json",
            path,
        ]
    )
    return json.loads(q)["streams"]


credit = (
    "Ferrari 458 Italia by vicent091036 via Three.js, https://sketchfab.com/models/57bf6cc56931426e87494f554df1dab6 "
    "CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ | new tires, brakes, paint, emblems, motion and lighting. "
    "Urban Street 02, Asphalt 02, Dark Brick Wall via Poly Haven CC0."
)


def encode():
    start = time.monotonic()
    # The paint and scene motion are entirely rendered. Film response is applied identically before splitting.
    grade = (
        "format=gbrp,curves=r='0/0.014 0.18/0.168 0.53/0.548 0.87/0.896 1/0.982':"
        "g='0/0.020 0.18/0.186 0.54/0.55 0.89/0.905 1/0.98':"
        "b='0/0.032 0.20/0.22 0.55/0.558 0.87/0.861 1/0.94',"
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,eq=saturation=0.91,"
        "noise=c0s=3:c0f=t+u:c0_seed=261215,split=2[fast][slow];"
        "[fast]select='not(mod(n,2))',settb=1/60,setpts=N[one];"
        "[slow]settb=1/30,setpts=N[quarter]"
    )
    base = [
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-threads",
        "5",
        "-crf",
        "15",
        "-pix_fmt",
        "yuv420p",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-movflags",
        "+faststart",
        "-metadata",
        "comment=" + credit,
    ]
    ff(
        "-framerate",
        "120",
        "-i",
        F / "%04d.png",
        "-i",
        O / "tracking.wav",
        "-filter_complex_threads",
        "5",
        "-filter_complex",
        grade,
        "-map",
        "[one]",
        "-map",
        "1:a",
        "-c:a",
        "aac",
        "-b:a",
        "256k",
        "-ar",
        "48000",
        "-r",
        "60",
        *base,
        "-metadata",
        "title=侧跟 · 4 秒原速",
        O / "tracking.mp4",
        "-map",
        "[quarter]",
        "-an",
        "-r",
        "30",
        *base,
        "-metadata",
        "title=侧跟 · 四分之一速",
        O / "quarter.mp4",
    )
    return round(time.monotonic() - start, 3)


def main():
    cost = records()
    sec = encode()
    manifest = dict(sum_frame_seconds=cost, encoding_seconds=sec, media={})
    for name in ["tracking.mp4", "quarter.mp4", "tracking.blend", "tracking.wav"]:
        p = O / name
        meta = dict(local=str(p), sha256=sha(p), bytes=p.stat().st_size)
        if p.suffix != ".blend":
            streams = meta["streams"] = probe(p)
            ff("-xerror", "-i", p, "-f", "null", "-")
            if p.suffix == ".mp4":
                slow = name == "quarter.mp4"
                v = streams[0]
                assert len(streams) == (1 if slow else 2)
                assert (v["width"], v["height"]) == (1920, 960)
                assert v["avg_frame_rate"] == ("30/1" if slow else "60/1")
                assert float(v["duration"]) == (16 if slow else 4)
                assert int(v["nb_frames"]) == (480 if slow else 240)
        manifest["media"][name] = meta
    analysis = sp.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            O / "tracking.mp4",
            "-vn",
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    (L / "sound-level.txt").write_text(
        analysis.stderr.split("Summary:")[-1].strip() + "\n"
    )
    (L / "delivery.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )
    print(cost, sec)


if __name__ == "__main__":
    main()

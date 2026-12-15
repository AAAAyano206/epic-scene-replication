"""Inspect real frames from the previously delivered cut, without adding motion."""
import hashlib
import json
from pathlib import Path
import subprocess as sp
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "2026-12-14-quayside" / "outputs" / "quayside.mp4"
EXPECTED = "674d9e89d9ff33b547c8cac87b82fc3e8179bce33c110dd5e0ddde719e7af27b"
# 0-based indices in the actual 1920 x 960 delivery. Fixed square film crops.
REGIONS = [
    ("departure", 545, 26, 412, 542, 388, 5),
    ("recoil", 410, 30, 1360, 338, 400, 5),
    ("bus-hit", 499, 30, 1260, 290, 660, 5),
]
TITLES = {"departure": "红车驶离   /   左后轮", "recoil": "蓝黄车相撞   /   黄车后轮",
          "bus-hit": "公交推撞   /   前轮"}
# First source frame, x, y, width and height in pre-edit 1344 x 768 takes.
NATIVE = {"departure": (0, 288, 420, 272, 272), "recoil": (0, 946, 276, 292, 276),
          "bus-hit": (22, 890, 272, 430, 350)}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ff(*args):
    sp.run(["ffmpeg", "-hide_banner", "-v", "error", "-nostdin", "-y", *args], check=True)


def captions(path, name, start, count):
    """Render a time ruler below the footage, leaving the original crops clear."""
    face = sp.check_output(["fc-match", "PingFang SC", "-f", "%{file}"], text=True)
    font = ImageFont.truetype(face, 26, index=7)
    digits = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 23)
    with path.open("wb") as output:
        for repeats, speed in [(1, "原速  1×"), (4, "慢放  ¼×")]:
            for i in range(count):
                frame = start + i
                bar = Image.new("RGB", (1448, 72), "#12171c")
                d = ImageDraw.Draw(bar)
                d.text((24, 34), TITLES[name], "#ffffff", font, anchor="lm")
                d.text((460, 34), speed, "#ffcd77", font, anchor="lm")
                d.text((932, 34), f"{frame / 24:06.3f} s    F {frame:03}", "#b9c8d4",
                       digits, anchor="rm")
                d.text((992, 34), "局部放大", "#e8eef4", font, anchor="lm")
                d.rectangle((1150,32,1420,36), "#37434c")
                d.rectangle((1150,32,1150 + round(270*(i+1)/count),36), "#ffcd77")
                output.write(bar.tobytes() * repeats)


def check_replay(result):
    """Match each slow-motion crop to the closest frame in its 1x sequence."""
    raw = sp.check_output(["ffmpeg", "-v", "error", "-i", result, "-vf",
                           "crop=480:480:968:0,scale=96:96,format=gray", "-f", "rawvideo", "-"])
    pixels = np.frombuffer(raw, np.uint8).reshape((-1, 96, 96)).astype(np.float32)
    offset = 0
    checks = {}
    for name, _, count, *_ in REGIONS:
        normal = pixels[offset:offset+count]
        replay = pixels[offset+count:offset+5*count]
        match = [np.argmin(np.abs(normal-frame).mean(axis=(1, 2))) for frame in replay]
        assert np.array_equal(match, np.repeat(np.arange(count), 4)), name
        checks[name] = len(match)
        offset += 5*count
    return checks


def main():
    assert sha(SOURCE) == EXPECTED
    out = HERE / "outputs"
    out.mkdir(exist_ok=True)
    for dirname in ["logs", "shots"]:
        (HERE/dirname).mkdir(exist_ok=True)
    log = {"source": str(SOURCE), "source_sha256": EXPECTED, "segments": []}
    parts = []
    for name, start, count, x, y, side, step in REGIONS:
        end = start + count
        part = out / (name + ".mp4")
        sheet = HERE / "shots" / (name + ".jpg")
        region = f"crop={side}:{side}:{x}:{y}"
        graph = (
            f"[0:v]trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS,split=2[a][b];"
            f"[a]drawbox=x={x}:y={y}:w={side}:h={side}:color=0xffc964@0.94:t=4,"
            "scale=960:480:flags=lanczos,pad=968:480:0:0:color=0x12171c[left];"
            f"[b]{region},scale=480:480:flags=lanczos[right];"
            "[left][right]hstack,setsar=1,split=2[f][s];"
            "[f]setpts=PTS-STARTPTS[normal];"
            "[s]setpts=4*(PTS-STARTPTS),tpad=stop_mode=clone:stop_duration=0.2,"
            f"fps=24,trim=end_frame={4*count},setpts=N/(24*TB)[slow];"
            "[normal][slow]concat=n=2:v=1:a=0,settb=1/24,setpts=N[picture];"
            "[1:v]format=yuv420p[bar];[picture][bar]vstack=shortest=1[out]"
        )
        with tempfile.TemporaryDirectory() as tmp:
            labels = Path(tmp) / "labels.rgb"
            captions(labels, name, start, count)
            ff("-i", SOURCE, "-f", "rawvideo", "-pix_fmt", "rgb24", "-video_size", "1448x72",
               "-framerate", "24", "-i", labels, "-filter_complex", graph, "-map", "[out]", "-an",
               "-r", "24", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "15", part)
        ff("-i", SOURCE, "-vf",
           f"trim=start_frame={start}:end_frame={end},select='not(mod(n,{step}))',"
           f"{region},scale=320:320:flags=lanczos,tile=3x2:padding=3",
           "-frames:v", "1", "-q:v", "2", "-update", "1", sheet)
        native = SOURCE.parent / (name + ".mp4")
        receipt = json.loads((SOURCE.parent.parent / "logs" / (name + ".json")).read_text())
        assert sha(native) == receipt["sha256"]
        first, nx, ny, nw, nh = NATIVE[name]
        ff("-i", native, "-vf", f"trim=start_frame={first}:end_frame={first+16},"
           f"crop={nw}:{nh}:{nx}:{ny},scale=272:-2,tile=4x4:padding=2", "-frames:v", "1",
           "-q:v", "2", "-update", "1", HERE / "shots" / (name + "-native.jpg"))
        parts.append(part)
        log["segments"].append(dict(shot=name, first=start, last=end-1, crop=[x,y,side,side],
                                    sheet_frames=list(range(start,end,step)), normal_frames=count,
                                    quarter_speed_frames=4*count, sha256=sha(part),
                                    native=str(native), native_sha256=sha(native),
                                    native_sheet_frames=[first, first+15]))
    result = out / "wheel-check.mp4"
    inputs = [s for part in parts for s in ("-i",part)]
    ff(*inputs, "-filter_complex","[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]", "-map","[v]",
       "-an","-r","24","-c:v","libx264","-crf","15","-pix_fmt","yuv420p","-movflags","+faststart",result)
    probe = json.loads(sp.check_output(["ffprobe","-v","error","-count_frames","-show_entries",
                         "stream=width,height,nb_read_frames,duration,avg_frame_rate","-of","json",result]))["streams"][0]
    assert int(probe["nb_read_frames"]) == sum(5*r[2] for r in REGIONS), probe
    assert probe['avg_frame_rate'] == '24/1'
    assert (probe['width'], probe['height']) == (1448, 552)
    ff("-xerror","-i",result,"-f","null","-")
    log.update(result=str(result), sha256=sha(result), bytes=result.stat().st_size, probe=probe,
               replay_checks=check_replay(result))
    (HERE / "logs" / "review.json").write_text(json.dumps(log,ensure_ascii=False,indent=2)+"\n")
    print(probe, sha(result))


if __name__ == "__main__":
    main()

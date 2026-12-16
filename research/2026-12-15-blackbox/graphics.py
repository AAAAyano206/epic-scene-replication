#!/usr/bin/env python3
"""Render the restrained diegetic graphics for SECOND TRACK.

Every output is a 1920x900 RGBA PNG named by its zero-based timeline frame.
The ranges are deliberately sparse, so the finishing pass can simply test for
the presence of ``gfx/{frame:04d}.png`` before compositing it over the picture.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


FPS = 24
W, H = 1920, 900
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "gfx"
META = ROOT / "graphics"
REPO = ROOT.parents[1]
DIALOGUE_WAV = REPO / ".runtime/blackbox-sound/dialogue.wav"
SANS_PATH = Path("/System/Library/Fonts/STHeiti Light.ttc")
SERIF_PATH = Path("/System/Library/Fonts/Supplemental/Songti.ttc")


def font(size: int, serif: bool = False) -> ImageFont.FreeTypeFont:
    path = SERIF_PATH if serif else SANS_PATH
    if not path.exists():
        raise FileNotFoundError(f"required CJK font missing: {path}")
    return ImageFont.truetype(str(path), size=size)


def frame_range(start: float, end: float) -> range:
    """A half-open range on the 24 fps programme clock."""
    return range(round(start * FPS), round(end * FPS))


RANGES = {
    "three-years-ago": frame_range(0.5, 3.0),
    "impact-black": frame_range(9.5, 10.05),
    "incident-file": frame_range(10.05, 14.0),
    "main-title": frame_range(14.15, 18.2),
    "recorder-backup": frame_range(31.25, 33.5),
    "pier-deadline": frame_range(34.8, 38.7),
    "two-track-recorder": frame_range(140.0, 156.0),
    "live-reveal": frame_range(281.25, 290.55),
}


def ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def fade(local: float, duration: float, edge: float = 0.35) -> float:
    return ease(min(local / edge, (duration - local) / edge, 1.0))


def tracked_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    face: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    tracking: int = 0,
) -> int:
    x, y = xy
    for char in text:
        draw.text((x, y), char, font=face, fill=fill)
        x += int(draw.textlength(char, font=face)) + tracking
    return x


def save(frame: int, image: Image.Image) -> None:
    if image.mode != "RGBA" or image.size != (W, H):
        raise ValueError(f"frame {frame} must be 1920x900 RGBA")
    image.save(OUT / f"{frame:04d}.png", compress_level=6)


def overlay_text(
    frames: range,
    title: str,
    subtitle: str | None,
    position: tuple[int, int],
    title_size: int,
    tracking: int = 3,
    serif: bool = False,
) -> None:
    duration = len(frames) / FPS
    for offset, n in enumerate(frames):
        local = offset / FPS
        a = max(1, round(255 * fade(local, duration, 0.42)))
        im = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(im)
        x, y = position
        # One warm-red register mark makes the typography feel printed into the film.
        d.rounded_rectangle((x, y - 4, x + 34, y), radius=2, fill=(175, 35, 30, a))
        tracked_text(d, (x, y + 17), title, font(title_size, serif), (239, 236, 226, a), tracking)
        if subtitle:
            tracked_text(d, (x + 1, y + 18 + title_size + 15), subtitle, font(22), (203, 203, 197, round(a * 0.82)), 2)
        save(n, im)


def render_three_years() -> None:
    overlay_text(RANGES["three-years-ago"], "三年前", None, (118, 75), 27, 5)


def render_impact_black() -> None:
    frames = RANGES["impact-black"]
    for offset, n in enumerate(frames):
        # First two frames retain a faint red exposure burn from the impact.
        red = max(0, 10 - offset * 5)
        save(n, Image.new("RGBA", (W, H), (red, 0, 0, 255)))


def paper_sheet() -> Image.Image:
    pw, ph = 1280, 770
    rng = np.random.default_rng(1707)
    low = rng.normal(0, 2.1, (math.ceil(ph / 3), math.ceil(pw / 3), 1))
    low = np.repeat(np.repeat(low, 3, axis=0), 3, axis=1)[:ph, :pw]
    base = np.empty((ph, pw, 4), dtype=np.uint8)
    base[:, :, :3] = np.clip(np.array([223, 214, 193]) + low, 0, 255)
    base[:, :, 3] = 255
    page = Image.fromarray(base, "RGBA")
    d = ImageDraw.Draw(page)
    ink = (40, 40, 35, 255)
    faint = (87, 84, 74, 255)
    red = (143, 34, 28, 225)
    d.rectangle((48, 42, pw - 48, ph - 42), outline=(69, 64, 54, 145), width=2)
    tracked_text(d, (102, 82), "赛事事故调查结论", font(58, True), ink, 8)
    tracked_text(d, (102, 156), "档案编号  HPR-17-03", font(22), faint, 2)
    d.line((102, 201, pw - 104, 201), fill=(74, 70, 61, 190), width=2)
    tracked_text(d, (104, 236), "涉事车辆", font(25), faint, 2)
    tracked_text(d, (329, 226), "17 号车", font(44, True), ink, 5)
    tracked_text(d, (697, 226), "车手因伤身亡", font(43, True), ink, 4)
    tracked_text(d, (104, 326), "技术检查", font(25), faint, 2)
    tracked_text(d, (329, 315), "制动系统    正常", font(42, True), ink, 5)
    tracked_text(d, (104, 421), "事故原因", font(25), faint, 2)
    tracked_text(d, (329, 405), "车手失误", font(54, True), (49, 41, 34, 255), 8)
    d.line((104, 501, pw - 105, 501), fill=(100, 94, 82, 115), width=1)
    tracked_text(d, (104, 532), "现场记录与技术附录封存。结论签发后归档。", font(22), faint, 1)
    tracked_text(d, (104, 577), "车队提交附件    车内录音一份", font(20), (98, 94, 84, 220), 2)
    # Ink bleeds are intentionally imperfect and slightly misregistered.
    d.rounded_rectangle((782, 372, 1125, 496), radius=5, outline=red, width=6)
    d.rounded_rectangle((790, 380, 1117, 488), radius=3, outline=(143, 34, 28, 105), width=2)
    tracked_text(d, (849, 399), "车手失误", font(44, True), red, 7)
    d.ellipse((1000, 554, 1170, 702), outline=(143, 34, 28, 155), width=6)
    tracked_text(d, (1024, 584), "结案", font(35, True), (143, 34, 28, 180), 5)
    return page


def archive_scene() -> Image.Image:
    rng = np.random.default_rng(20260317)
    sh, sw = 980, 2100
    # Coarse grain survives compression while remaining stable between frames.
    coarse = rng.integers(-6, 7, (sh // 5, sw // 5, 1), dtype=np.int16)
    coarse = np.repeat(np.repeat(coarse, 5, 0), 5, 1)[:sh, :sw]
    yy, xx = np.mgrid[:sh, :sw]
    wood = np.empty((sh, sw, 4), dtype=np.uint8)
    stripes = 5.0 * np.sin(xx / 92.0) + 2.0 * np.sin(xx / 21.0)
    for k, base in enumerate((30, 27, 25)):
        wood[:, :, k] = np.clip(base + stripes + coarse[:, :, 0], 0, 255)
    wood[:, :, 3] = 255
    scene = Image.fromarray(wood, "RGBA")
    # Out-of-focus evidence objects frame the file without competing with it.
    props = Image.new("RGBA", (sw, sh))
    p = ImageDraw.Draw(props)
    p.ellipse((135, 105, 500, 470), fill=(12, 14, 14, 225), outline=(110, 99, 79, 80), width=12)
    p.ellipse((228, 201, 406, 379), outline=(124, 117, 103, 95), width=22)
    p.rounded_rectangle((1615, 645, 2030, 920), radius=38, fill=(9, 11, 11, 240), outline=(133, 39, 29, 120), width=7)
    p.line((1700, 720, 1955, 720), fill=(112, 107, 95, 100), width=7)
    props = props.filter(ImageFilter.GaussianBlur(12))
    scene.alpha_composite(props)
    shadow = Image.new("RGBA", (1430, 900))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((60, 65, 1365, 840), radius=6, fill=(0, 0, 0, 145))
    shadow = shadow.filter(ImageFilter.GaussianBlur(21))
    shadow = shadow.rotate(2.0, resample=Image.Resampling.BICUBIC, expand=True)
    scene.alpha_composite(shadow, (346, 46))
    page = paper_sheet().rotate(2.0, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=(0, 0, 0, 0))
    scene.alpha_composite(page, (410, 77))
    # Warm practical from the left, hard falloff toward the corners.
    pixels = np.asarray(scene).astype(np.float32)
    cx, cy = 870.0, 410.0
    radial = np.sqrt(((xx - cx) / 1480) ** 2 + ((yy - cy) / 820) ** 2)
    gain = np.clip(1.17 - 0.53 * radial, 0.48, 1.08)[..., None]
    pixels[:, :, :3] *= gain
    pixels[:, :, 0] *= 1.05
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8), "RGBA")


def render_incident_file() -> None:
    scene = archive_scene()
    frames = RANGES["incident-file"]
    for offset, n in enumerate(frames):
        q = ease(offset / max(1, len(frames) - 1))
        # A 4.5% slow macro push, with a restrained handheld settling drift.
        zoom = 1.0 + 0.045 * q
        cw, ch = round(W / zoom), round(H / zoom)
        dx = round(15 * q + 2.2 * math.sin(offset * 0.07))
        dy = round(-8 * q + 1.2 * math.sin(offset * 0.11))
        x0 = (scene.width - cw) // 2 + dx
        y0 = (scene.height - ch) // 2 + dy
        im = scene.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.LANCZOS)
        # Fade up from impact black without a synthetic white flash.
        if offset < 8:
            im = Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), im, ease(offset / 7))
        save(n, im)


def render_title() -> None:
    frames = RANGES["main-title"]
    duration = len(frames) / FPS
    for offset, n in enumerate(frames):
        local = offset / FPS
        a = max(1, round(255 * fade(local, duration, 0.55)))
        im = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(im)
        x, y = 115, 628
        d.rectangle((x, y, x + 5, y + 94), fill=(166, 35, 29, a))
        tracked_text(d, (x + 28, y - 18), "第二轨", font(76, True), (239, 235, 223, a), 12)
        tracked_text(d, (x + 32, y + 83), "现在 · 海港 05:35", font(23), (205, 203, 196, round(a * 0.88)), 3)
        save(n, im)


def device_waveform(
    draw: ImageDraw.Image,
    levels: list[float],
    y: int,
    x0: int,
    x1: int,
    colour: tuple[int, int, int, int],
) -> None:
    """Draw a physical LCD envelope from the sampled dialogue, one column per bin."""
    width = x1 - x0
    columns = min(width, len(levels))
    for i in range(columns):
        source = round(i * (len(levels) - 1) / max(1, columns - 1))
        x = x0 + round(i * width / max(1, columns - 1))
        amplitude = 2 + round(levels[source] * 34)
        draw.line((x, y - amplitude, x, y + amplitude), fill=colour, width=1)


def recorder_scene(levels: list[float]) -> Image.Image:
    """A sharp LCD held inside a slightly soft, used metal data recorder."""
    sw, sh = 2100, 980
    rng = np.random.default_rng(170031)
    coarse = rng.integers(-5, 6, (math.ceil(sh / 4), math.ceil(sw / 4), 1), dtype=np.int16)
    coarse = np.repeat(np.repeat(coarse, 4, 0), 4, 1)[:sh, :sw]
    yy, xx = np.mgrid[:sh, :sw]
    radial = np.sqrt(((xx - 1050) / 1470) ** 2 + ((yy - 480) / 740) ** 2)
    base = np.empty((sh, sw, 4), dtype=np.uint8)
    for channel, value in enumerate((16, 18, 19)):
        base[:, :, channel] = np.clip(value + coarse[:, :, 0] - radial * 8, 0, 255)
    base[:, :, 3] = 255
    scene = Image.fromarray(base, "RGBA")

    # Soft foreground body and defocused controls establish scale and depth.
    body = Image.new("RGBA", (sw, sh))
    d = ImageDraw.Draw(body)
    d.rounded_rectangle((175, 45, 1925, 920), radius=86, fill=(23, 26, 27, 255), outline=(76, 78, 76, 190), width=5)
    d.rounded_rectangle((210, 79, 1890, 884), radius=68, outline=(3, 4, 4, 225), width=22)
    for sx, sy in ((258, 132), (1842, 132), (258, 833), (1842, 833)):
        d.ellipse((sx - 20, sy - 20, sx + 20, sy + 20), fill=(41, 44, 44, 255), outline=(107, 107, 101, 135), width=3)
        d.line((sx - 9, sy, sx + 9, sy), fill=(8, 9, 9, 210), width=3)
    d.rounded_rectangle((1610, 754, 1790, 822), radius=25, fill=(12, 13, 13, 255), outline=(63, 64, 61, 190), width=3)
    d.ellipse((1641, 775, 1661, 795), fill=(41, 124, 87, 220))
    d.ellipse((1711, 775, 1731, 795), fill=(68, 71, 67, 220))
    body = body.filter(ImageFilter.GaussianBlur(2.2))
    scene.alpha_composite(body)

    # The inner bezel and display are the plane of focus.
    sharp = Image.new("RGBA", (sw, sh))
    d = ImageDraw.Draw(sharp)
    d.rounded_rectangle((310, 125, 1790, 747), radius=37, fill=(5, 7, 8, 255), outline=(74, 76, 72, 255), width=7)
    d.rounded_rectangle((334, 149, 1766, 723), radius=23, fill=(6, 18, 19, 255), outline=(1, 2, 2, 255), width=9)
    # Fine pixel matrix and scanlines remain visible under the glyphs.
    for x in range(352, 1750, 5):
        d.line((x, 163, x, 709), fill=(72, 121, 113, 12), width=1)
    for y in range(163, 710, 5):
        d.line((348, y, 1752, y), fill=(72, 121, 113, 14), width=1)
    glow = (164, 230, 205, 255)
    dim = (96, 152, 137, 235)
    muted = (69, 111, 102, 210)
    d.ellipse((393, 204, 411, 222), fill=(87, 223, 153, 255))
    tracked_text(d, (435, 184), "本机备份完成", font(40), glow, 5)
    tracked_text(d, (1434, 193), "双通道", font(22), dim, 3)
    d.line((392, 252, 1708, 252), fill=(82, 136, 124, 105), width=2)

    car = track_levels(levels, SPEECH["car"])
    pit = track_levels(levels, SPEECH["pit"])
    tracked_text(d, (400, 310), "01  车内", font(31), glow, 4)
    tracked_text(d, (400, 471), "02  维修席", font(31), glow, 3)
    d.line((704, 362, 1686, 362), fill=(54, 91, 83, 180), width=1)
    d.line((704, 523, 1686, 523), fill=(54, 91, 83, 180), width=1)
    device_waveform(d, car, 362, 704, 1686, (143, 219, 194, 235))
    device_waveform(d, pit, 523, 704, 1686, (143, 219, 194, 235))
    tracked_text(d, (400, 622), "REC-17    48 kHz    校验通过", font(21), muted, 3)
    d.rounded_rectangle((1515, 609, 1692, 649), radius=4, outline=(87, 151, 135, 160), width=2)
    tracked_text(d, (1545, 613), "已保存", font(19), dim, 3)
    scene.alpha_composite(sharp)
    return scene


def render_recorder_backup() -> None:
    levels = extract_dialogue_envelope()
    scene = recorder_scene(levels)
    frames = RANGES["recorder-backup"]
    for offset, n in enumerate(frames):
        q = ease(offset / max(1, len(frames) - 1))
        # Slow 3% macro push with sub-pixel settling drift.
        zoom = 1.0 + 0.03 * q
        cw, ch = round(W / zoom), round(H / zoom)
        dx = round(7 * q + 1.5 * math.sin(offset * 0.12))
        dy = round(-4 * q)
        x0 = (scene.width - cw) // 2 + dx
        y0 = (scene.height - ch) // 2 + dy
        im = scene.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.LANCZOS)
        # A real glass reflection glides over the face while the LCD stays readable.
        glass = Image.new("RGBA", (W, H))
        gd = ImageDraw.Draw(glass)
        hx = -320 + round(offset * 40)
        gd.polygon(((hx, 105), (hx + 270, 105), (hx + 720, 720), (hx + 450, 720)), fill=(207, 228, 224, 18))
        glass = glass.filter(ImageFilter.GaussianBlur(18))
        im.alpha_composite(glass)
        # Full opacity is required because this is a cutaway insert, not an overlay.
        if im.getchannel("A").getextrema() != (255, 255):
            raise RuntimeError("recorder macro must be fully opaque")
        save(n, im)


def render_pier_deadline() -> None:
    overlay_text(RANGES["pier-deadline"], "三号码头", "05:40 离港", (118, 82), 29, 5)


SPEECH = {
    "car": [(141.2, 144.8)],
    "pit": [(146.3, 149.8), (152.1, 155.8)],
}


def source_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def extract_dialogue_envelope() -> list[float]:
    """Use FFmpeg to sample the real dialogue bed for the 140–156s insert."""
    raw_path = META / "dialogue-140-156.f32le"
    meta_path = META / "dialogue-envelope.json"
    start, duration, rate = 140.0, 16.0, 480
    expected_samples = round(duration * rate)
    if DIALOGUE_WAV.exists():
        command = [
            "ffmpeg", "-v", "error", "-nostdin", "-ss", str(start), "-t", str(duration),
            "-i", str(DIALOGUE_WAV), "-map", "0:a:0", "-ac", "1", "-ar", str(rate),
            "-c:a", "pcm_f32le", "-f", "f32le", "pipe:1",
        ]
        raw = subprocess.run(command, check=True, stdout=subprocess.PIPE).stdout
        if len(raw) != expected_samples * 4:
            raise RuntimeError(f"FFmpeg returned {len(raw)} bytes, expected {expected_samples * 4}")
        raw_path.write_bytes(raw)
        source_sha = source_digest(DIALOGUE_WAV)
    elif raw_path.exists() and meta_path.exists():
        raw = raw_path.read_bytes()
        source_sha = json.loads(meta_path.read_text())["source_sha256"]
    else:
        raise FileNotFoundError(f"dialogue source and compact extract are both missing: {DIALOGUE_WAV}")
    samples = np.frombuffer(raw, dtype="<f4")
    if samples.size != expected_samples or not np.isfinite(samples).all():
        raise RuntimeError("invalid compact dialogue sample data")
    samples_per_frame = rate // FPS
    blocks = samples.reshape(len(RANGES["two-track-recorder"]), samples_per_frame)
    rms = np.sqrt(np.mean(np.square(blocks, dtype=np.float64), axis=1))
    nonzero = rms[rms > 1e-6]
    scale = float(np.percentile(nonzero, 98)) if nonzero.size else 1.0
    levels = np.clip(rms / max(scale, 1e-6), 0, 1).round(6).tolist()
    record = {
        "source": ".runtime/blackbox-sound/dialogue.wav",
        "source_sha256": source_sha,
        "extract": {"start": start, "duration": duration, "sample_rate": rate, "channels": 1, "format": "f32le"},
        "raw_file": raw_path.name,
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "envelope": {"fps": FPS, "method": "per-frame RMS normalized at nonzero p98", "levels": levels},
    }
    meta_path.write_text(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
    return levels


def in_intervals(t: float, intervals: list[tuple[float, float]]) -> bool:
    return any(start <= t <= end for start, end in intervals)


def track_levels(levels: list[float], intervals: list[tuple[float, float]]) -> list[float]:
    return [level if in_intervals(140 + (i + 0.5) / FPS, intervals) else 0.0 for i, level in enumerate(levels)]


def envelope_polygon(levels: list[float], y: int, height: float, upto: int | None = None) -> list[tuple[int, int]]:
    x0, x1 = 250, 1770
    count = len(levels) if upto is None else max(2, min(len(levels), upto))
    xs = [round(x0 + i * (x1 - x0) / (len(levels) - 1)) for i in range(count)]
    upper = [(x, round(y - max(1.0, levels[i] * height))) for i, x in enumerate(xs)]
    lower = [(x, round(y + max(1.0, levels[i] * height))) for i, x in reversed(list(enumerate(xs)))]
    return upper + lower


def render_two_tracks() -> None:
    frames = RANGES["two-track-recorder"]
    duration = len(frames) / FPS
    actual = extract_dialogue_envelope()
    car_levels = track_levels(actual, SPEECH["car"])
    pit_levels = track_levels(actual, SPEECH["pit"])
    for offset, n in enumerate(frames):
        t = n / FPS
        a = max(1 / 255, fade(offset / FPS, duration, 0.32))
        car = car_levels[offset]
        pit = pit_levels[offset]
        im = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((78, 556, 1840, 727), radius=10, fill=(8, 11, 13, round(112 * a)), outline=(216, 211, 198, round(33 * a)), width=1)
        tracked_text(d, (102, 572), "录音原始双轨", font(18), (217, 213, 202, round(170 * a)), 2)
        d.line((248, 620, 1774, 620), fill=(190, 189, 180, round(25 * a)), width=1)
        d.line((248, 684, 1774, 684), fill=(190, 189, 180, round(25 * a)), width=1)
        car_on = car > 0.08
        pit_on = pit > 0.08
        tracked_text(d, (103, 606), "车内", font(21), (238, 227, 207, round((230 if car_on else 100) * a)), 3)
        tracked_text(d, (103, 669), "维修席", font(21), (238, 227, 207, round((230 if pit_on else 100) * a)), 2)
        # The dim silhouettes show the real 16-second recording. The brighter
        # portion is the section that has actually played at this timeline frame.
        d.polygon(envelope_polygon(car_levels, 620, 27), fill=(221, 55, 43, round(47 * a)))
        d.polygon(envelope_polygon(pit_levels, 684, 27), fill=(217, 206, 181, round(42 * a)))
        played = min(len(actual), offset + 2)
        d.polygon(envelope_polygon(car_levels, 620, 27, played), fill=(221, 55, 43, round(205 * a)))
        d.polygon(envelope_polygon(pit_levels, 684, 27, played), fill=(217, 206, 181, round(205 * a)))
        sweep = round(250 + offset * 1520 / (len(frames) - 1))
        d.line((sweep, 594, sweep, 706), fill=(228, 57, 44, round(105 * a)), width=1)
        save(n, im)


def render_live_reveal() -> None:
    frames = RANGES["live-reveal"]
    duration = len(frames) / FPS
    for offset, n in enumerate(frames):
        local = offset / FPS
        a = max(1, round(255 * fade(local, duration, 0.35)))
        im = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(im)
        # Kept high in frame so the live testimony subtitles retain their own space.
        d.rounded_rectangle((92, 76, 651, 188), radius=6, fill=(9, 12, 14, round(a * 0.72)))
        d.rectangle((92, 76, 183, 115), fill=(166, 31, 27, a))
        d.ellipse((108, 88, 120, 100), fill=(245, 229, 213, a))
        tracked_text(d, (130, 82), "直播", font(20), (251, 246, 236, a), 2)
        tracked_text(d, (202, 82), "三号码头", font(20), (224, 220, 210, round(a * 0.93)), 2)
        tracked_text(d, (115, 128), "17号车事故录音首次公开", font(28), (245, 241, 230, a), 2)
        d.rectangle((92, 188, 651, 191), fill=(166, 31, 27, round(a * 0.9)))
        save(n, im)


def create_preview() -> Path:
    picks = [24, 230, 286, 778, 386, 870, 3432, 3660, 6805]
    thumb_w, thumb_h = 640, 300
    sheet = Image.new("RGB", (thumb_w * 3, thumb_h * 3), (18, 18, 18))
    label = font(19)
    for i, n in enumerate(picks):
        frame = Image.open(OUT / f"{n:04d}.png").convert("RGBA")
        # Transparent overlays are shown over a neutral moving-picture proxy.
        ground = Image.new("RGBA", frame.size, (31, 38, 43, 255))
        ground.alpha_composite(frame)
        ground = ground.convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        gd = ImageDraw.Draw(ground)
        gd.rounded_rectangle((thumb_w - 122, 12, thumb_w - 12, 42), radius=4, fill=(0, 0, 0, 165))
        gd.text((thumb_w - 112, 16), f"{n/FPS:06.2f}s", font=label, fill=(240, 240, 234))
        sheet.paste(ground, ((i % 3) * thumb_w, (i // 3) * thumb_h))
    path = META / "preview.jpg"
    sheet.save(path, quality=88, optimize=True)
    return path


def self_check(preview: Path) -> dict:
    expected = sorted(n for frames in RANGES.values() for n in frames)
    actual = sorted(int(p.stem) for p in OUT.glob("*.png") if p.stem.isdigit())
    if actual != expected:
        missing = sorted(set(expected) - set(actual))[:12]
        extra = sorted(set(actual) - set(expected))[:12]
        raise RuntimeError(f"timeline mismatch, missing={missing}, extra={extra}")
    full_opacity = set(RANGES["impact-black"]) | set(RANGES["incident-file"]) | set(RANGES["recorder-backup"])
    total_bytes = 0
    for n in expected:
        path = OUT / f"{n:04d}.png"
        total_bytes += path.stat().st_size
        with Image.open(path) as im:
            if im.size != (W, H) or im.mode != "RGBA":
                raise RuntimeError(f"invalid PNG contract at {path}")
            extrema = im.getchannel("A").getextrema()
            if n in full_opacity and extrema != (255, 255):
                raise RuntimeError(f"opaque insert has transparency at {path}")
            if n not in full_opacity and extrema[1] == 0:
                raise RuntimeError(f"overlay has no visible pixels at {path}")
    dialogue = ROOT / "dialogue.tsv"
    with dialogue.open(newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    timed_lines = {(row["role"], row["text"]): float(row["start"]) for row in rows}
    if timed_lines.get(("父", "刹车踏板是软的。你们检查过吗？")) != 141.2:
        raise RuntimeError("two-track overlay no longer matches the dialogue timeline")
    if timed_lines.get(("记者", "刚才各位听到的，是车队隐瞒了三年的录音。")) != 281.35:
        raise RuntimeError("live graphic no longer matches the dialogue timeline")
    audio_meta = json.loads((META / "dialogue-envelope.json").read_text())
    raw_audio = (META / audio_meta["raw_file"]).read_bytes()
    if hashlib.sha256(raw_audio).hexdigest() != audio_meta["raw_sha256"]:
        raise RuntimeError("compact FFmpeg dialogue extract failed its checksum")
    if len(audio_meta["envelope"]["levels"]) != len(RANGES["two-track-recorder"]):
        raise RuntimeError("dialogue envelope does not cover the full two-track insert")
    result = {
        "contract": {"width": W, "height": H, "fps": FPS, "mode": "RGBA", "frame_naming": "zero-based absolute timeline"},
        "ranges": {k: {"first": v.start, "last": v.stop - 1, "frames": len(v)} for k, v in RANGES.items()},
        "frames": len(expected),
        "total_bytes": total_bytes,
        "preview_sha256": hashlib.sha256(preview.read_bytes()).hexdigest(),
        "checks": ["exact sparse frame set", "RGBA dimensions", "opaque incident and recorder inserts", "visible transparent overlays", "real dialogue extract checksum and frame coverage"],
    }
    (META / "manifest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-only", action="store_true", help="validate existing files without rendering")
    parser.add_argument("--tracks-only", action="store_true", help="refresh only the real-audio dual-track insert")
    parser.add_argument("--recorder-only", action="store_true", help="refresh only the physical recorder insert")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    META.mkdir(parents=True, exist_ok=True)
    if sum((args.check_only, args.tracks_only, args.recorder_only)) > 1:
        parser.error("--check-only, --tracks-only and --recorder-only are mutually exclusive")
    if args.recorder_only:
        render_recorder_backup()
    elif args.tracks_only:
        render_two_tracks()
    elif not args.check_only:
        render_three_years()
        render_impact_black()
        render_incident_file()
        render_title()
        render_recorder_backup()
        render_pier_deadline()
        render_two_tracks()
        render_live_reveal()
    preview = create_preview()
    result = self_check(preview)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

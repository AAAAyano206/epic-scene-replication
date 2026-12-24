#!/usr/bin/env python3
"""Build labeled post-blind G52 paired comparisons (viewing aid only).

For each seed s1/s2/s3 this reads the already-frozen public 96-frame 24 fps
1344x624 evaluation media:
  top    = G51 G2 rebound (local roof rebound ON)
  bottom = G52 norebound (local roof rebound OFF)
and writes:
  review/g52-pair-s<seed>-full.mp4    96 frames / 4.000 s @ 24 fps
  review/g52-pair-s<seed>-slow4x.mp4  384 frames / 16.000 s @ 24 fps (exact 4x hold)
  review/g52-pair-s<seed>-keys.jpg    static same-frame samples + separate diff heatmap row

Labels are 0-based frame numbers F00-F95 and are drawn in separate 34 px
banners outside the source image area; source frames are not cropped,
overlaid, retimed (except the explicit 4x hold), or otherwise altered.
All videos are silent H.264 yuv420p and saved as ordinary Git blobs.
No new generation, no source/take modification, and labels are applied only
after the blind review/unblinding as a viewing aid (not reviewer evidence).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

G52 = Path(__file__).resolve().parents[1]
RESEARCH = G52.parent
G51 = RESEARCH / "2026-12-24-g51"
REVIEW = G52 / "review"
EVID = G52 / "evidence"

W, H = 1344, 624
BANNER_H = 34
OUT_W, OUT_H = W, 2 * (H + BANNER_H)
FPS = 24
MAX_BYTES = 45 * 1024 * 1024
KEY_FRAMES = [14, 24, 34, 37, 40, 42, 44, 48, 50, 54, 60, 64, 68, 84]
COL_TOP = (40, 150, 255)   # BGR orange accent: G51 G2 rebound, roof rebound ON
COL_BOT = (230, 210, 60)   # BGR cyan accent: G52 norebound, roof rebound OFF
COL_HEAT = (180, 180, 180)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def input_records() -> dict[int, tuple[Path, str, Path, str]]:
    g51_items = json.loads((G51 / "evidence/media.json").read_text())["items"]
    g52_items = json.loads((G52 / "evidence/media.json").read_text())["items"]
    out = {}
    for s in (1, 2, 3):
        old_key = f"g2-rebound-s{s}"
        new_key = f"g52-norebound-s{s}"
        old = G51 / g51_items[old_key]["media"]
        new = G52 / g52_items[new_key]["media"]
        old_sha = g51_items[old_key]["media_sha256"]
        new_sha = g52_items[new_key]["media_sha256"]
        for p, want in ((old, old_sha), (new, new_sha)):
            if not p.is_file():
                raise SystemExit(f"missing input {p}")
            got = sha256(p)
            if got != want:
                raise SystemExit(f"input hash mismatch {p}: {got} != {want}")
        out[s] = (old, old_sha, new, new_sha)
    return out


def read96(path: Path) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, im = cap.read()
        if not ok:
            break
        if im.shape[:2] != (H, W):
            raise SystemExit(f"bad frame shape {path}: {im.shape}")
        frames.append(im)
    cap.release()
    if len(frames) != 96:
        raise SystemExit(f"expected 96 frames in {path}, got {len(frames)}")
    return frames


def draw_banner(frame: np.ndarray, label: str, color: tuple[int, int, int], f: int) -> np.ndarray:
    bar = np.full((BANNER_H, W, 3), 18, np.uint8)
    bar[:4] = color
    ft = f"F{f:02d}"
    frame_scale, frame_th = 0.68, 2
    (fw, _), _ = cv2.getTextSize(ft, cv2.FONT_HERSHEY_SIMPLEX, frame_scale, frame_th)
    fx = W - 12 - fw
    avail = fx - 24
    scale, th = 0.68, 2
    while scale > 0.35:
        (tw, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, th)
        if tw <= avail:
            break
        scale -= 0.02
    cv2.putText(bar, label, (12, 24), cv2.FONT_HERSHEY_SIMPLEX, scale, color, th, cv2.LINE_AA)
    cv2.putText(bar, ft, (fx, 24), cv2.FONT_HERSHEY_SIMPLEX, frame_scale, (255, 255, 255), frame_th, cv2.LINE_AA)
    return np.vstack([bar, frame])


def compose(top: np.ndarray, bottom: np.ndarray, labels: tuple[str, str], f: int) -> np.ndarray:
    return np.vstack([
        draw_banner(top, labels[0], COL_TOP, f),
        draw_banner(bottom, labels[1], COL_BOT, f),
    ])


def write_video(path: Path, frames) -> None:
    tmp = path.with_suffix(".tmp.mp4")
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OUT_W}x{OUT_H}", "-r", str(FPS), "-i", "-",
        "-an", "-c:v", "libx264", "-crf", "19", "-preset", "veryfast",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp),
    ]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit(f"ffmpeg failed for {path}")
    tmp.replace(path)


def probe(path: Path) -> dict:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,duration,pix_fmt",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    streams = json.loads(r.stdout)["streams"]
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    video = [s for s in streams if s.get("codec_type") == "video"]
    if len(video) != 1 or audio:
        raise SystemExit(f"unexpected streams in {path}: {streams}")
    v = video[0]
    meta = {
        "width": int(v["width"]),
        "height": int(v["height"]),
        "fps": v["r_frame_rate"],
        "frames": int(v["nb_frames"]),
        "duration": float(v["duration"]),
        "codec": v["codec_name"],
        "pix_fmt": v["pix_fmt"],
        "audio_streams": 0,
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
    }
    if meta["bytes"] >= MAX_BYTES:
        raise SystemExit(f"file too large: {path} {meta['bytes']} bytes")
    return meta


def heat(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2)
    d = np.clip(d * 4, 0, 255).astype(np.uint8)
    return cv2.applyColorMap(d, cv2.COLORMAP_INFERNO)


def write_keys(path: Path, top: list[np.ndarray], bottom: list[np.ndarray], labels: tuple[str, str]) -> tuple[int, int]:
    tw, th = 224, 104
    row_w = tw * len(KEY_FRAMES)

    def row(frames: list[np.ndarray], label: str, color: tuple[int, int, int]) -> np.ndarray:
        strip = np.full((30, row_w, 3), 18, np.uint8)
        strip[:3] = color
        scale = 0.66
        while scale > 0.35:
            (twl, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, 2)
            if twl <= row_w - 20:
                break
            scale -= 0.02
        cv2.putText(strip, label, (10, 22), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 2, cv2.LINE_AA)
        tiles = []
        for f in KEY_FRAMES:
            tbar = np.full((22, tw, 3), 18, np.uint8)
            cv2.putText(tbar, f"F{f:02d}", (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0, 255, 255), 1, cv2.LINE_AA)
            im = cv2.resize(frames[f], (tw, th), interpolation=cv2.INTER_AREA)
            tiles.append(np.vstack([tbar, im]))
        return np.vstack([strip, np.hstack(tiles)])

    sheet = np.vstack([
        row(top, labels[0] + " | keyframes", COL_TOP),
        row(bottom, labels[1] + " | keyframes", COL_BOT),
        row([heat(top[f], bottom[f]) for f in range(96)],
            "ABS DIFF heatmap (max channel |rebound - norebound| x4) | separate panel, not overlaid", COL_HEAT),
    ])
    if not cv2.imwrite(str(path), sheet, [cv2.IMWRITE_JPEG_QUALITY, 90]):
        raise SystemExit(f"failed to write {path}")
    return sheet.shape[1], sheet.shape[0]


def main() -> None:
    REVIEW.mkdir(exist_ok=True)
    EVID.mkdir(exist_ok=True)
    records = input_records()
    out = {
        "schema": "g52-labeled-pair-review/1",
        "role": "POST-BLIND viewing aid only; not reviewer evidence, not a gate, no new generation; labels were absent during blind review.",
        "layout": {
            "top": "G51 G2 rebound (local roof rebound ON; reused control)",
            "bottom": "G52 norebound (local roof rebound OFF; new arm)",
            "width": OUT_W,
            "height": OUT_H,
            "banner_height": BANNER_H,
            "fps": "24/1",
            "frame_index": "0-based F00-F95; slow4x holds each source frame exactly 4 times -> 384 frames / 16.0 s",
            "content_note": "Labels/diff row are separate panels; source image area is not cropped, overlaid, or content-altered. Diff heatmap = per-pixel max-channel abs difference x4 for viewing only.",
        },
        "inputs": {},
        "items": {},
    }
    for s in (1, 2, 3):
        old, old_sha, new, new_sha = records[s]
        top = read96(old)
        bottom = read96(new)
        labels = (
            f"G51 G2 rebound-s{s} | local roof rebound ON | seed s{s} | post-blind label",
            f"G52 norebound-s{s} | local roof rebound OFF | seed s{s} | post-blind label",
        )
        out["inputs"][f"seed{s}"] = {
            "g51_rebound": {"path": f"../2026-12-24-g51/{old.relative_to(G51).as_posix()}", "sha256": old_sha},
            "g52_norebound": {"path": new.relative_to(G52).as_posix(), "sha256": new_sha},
        }
        full = REVIEW / f"g52-pair-s{s}-full.mp4"
        slow = REVIEW / f"g52-pair-s{s}-slow4x.mp4"
        keys = REVIEW / f"g52-pair-s{s}-keys.jpg"
        composed = [compose(top[f], bottom[f], labels, f) for f in range(96)]
        write_video(full, composed)
        write_video(slow, (frame for frame in composed for _ in range(4)))
        kw, kh = write_keys(keys, top, bottom, labels)
        rec = {}
        for key, path, exp_frames, exp_dur in (
            ("full", full, 96, 4.0),
            ("slow4x", slow, 384, 16.0),
        ):
            meta = probe(path)
            if (meta["width"], meta["height"], meta["fps"], meta["frames"], meta["duration"], meta["codec"], meta["pix_fmt"]) != (
                OUT_W, OUT_H, "24/1", exp_frames, exp_dur, "h264", "yuv420p"
            ):
                raise SystemExit(f"bad output metadata {path}: {meta}")
            rec[key] = {"path": path.relative_to(G52).as_posix(), **meta}
        rec["keys"] = {
            "path": keys.relative_to(G52).as_posix(),
            "frame_ids": KEY_FRAMES,
            "bytes": keys.stat().st_size,
            "sha256": sha256(keys),
            "width": kw,
            "height": kh,
        }
        out["items"][f"pair-s{s}"] = rec
        print(f"built s{s}:", full.name, full.stat().st_size, slow.name, slow.stat().st_size, keys.name, keys.stat().st_size)
    (EVID / "review-media.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print("wrote", EVID / "review-media.json")


if __name__ == "__main__":
    main()

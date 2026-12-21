#!/usr/bin/env python3
"""Render the corrected four-second D shot at native 120 Hz and delivery 24 Hz."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import cv2 as cv
import numpy as np

from prepare_shader import build as build_shader_view


ROOT = Path(__file__).resolve().parents[3]
PUBLIC = Path(__file__).resolve().parent
RUNTIME = ROOT / ".runtime/ratchet/lock"
SOURCE_RUNTIME = ROOT / ".runtime/rivet"
SOURCE_STAGE = ROOT / "research/2026-12-21-rivet/stage"
FOURWAY = ROOT / "research/2026-12-21-fourway/plate/build.py"
OUT_120 = PUBLIC / "locked-120.mp4"
OUT_24 = PUBLIC / "locked.mp4"
FRAMES = 480
WIDTH, HEIGHT = 1344, 624


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_runtime() -> Path:
    """Build a private asset view, replacing only the deformation cache."""
    asset_root = RUNTIME / "assets-root"
    asset_root.mkdir(parents=True, exist_ok=True)
    for source in SOURCE_RUNTIME.iterdir():
        if source.name == "taurus":
            continue
        target = asset_root / source.name
        if not target.exists():
            target.symlink_to(source)
    taurus = asset_root / "taurus"
    taurus.mkdir(exist_ok=True)
    for source in (SOURCE_RUNTIME / "taurus").iterdir():
        if source.name == "buckle.npz":
            continue
        target = taurus / source.name
        if not target.exists():
            target.symlink_to(source)
    locked = RUNTIME / "buckle-locked.npz"
    target = taurus / "buckle.npz"
    if target.is_symlink():
        target.unlink()
    if not target.exists():
        target.symlink_to(locked)
    return asset_root


def prepare_project_view() -> Path:
    """Use a private shader while keeping inherited geometry read-only."""
    shader = build_shader_view(SOURCE_STAGE, RUNTIME / "project-root")
    return shader.parents[1]


def load_fourway():
    spec = importlib.util.spec_from_file_location("fourway_plate", FOURWAY)
    if spec is None or spec.loader is None:
        raise RuntimeError(FOURWAY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def encoder(path: Path, fps: int) -> subprocess.Popen:
    path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-threads", "3", "-preset", "fast", "-bf", "0",
        "-crf", "14", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
        "-color_trc", "bt709", "-color_primaries", "bt709", "-movflags", "+faststart",
        "-metadata", "title=Ratchet locked-side physical collision",
        "-metadata", "comment=Original animation; Malaga Urban Dataset Extract 04 CC BY 4.0",
        str(path),
    ]
    return subprocess.Popen(command, stdin=subprocess.PIPE)


def probe(path: Path) -> dict:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
        "-show_entries", "stream=width,height,r_frame_rate,nb_read_frames:format=duration",
        "-of", "json", str(path),
    ])
    return json.loads(raw)


def render() -> dict:
    asset_root = prepare_runtime()
    project_root = prepare_project_view()
    os.environ["RIVET_ASSETS"] = str(asset_root)
    os.environ["TAURUS"] = "1"
    os.environ["BUCKLE"] = "1"
    sys.path.insert(0, str(SOURCE_STAGE))
    import project
    project.D = project_root
    from production import draw, init
    from route import HIT

    fourway = load_fourway()
    world, scene = init(samples=4)
    capture = fourway.install_measurement_bank(scene)
    # One draw per physical sample.  Drawing twice is not a harmless ID pass
    # because Scene also advances persistent scrape/mark state during draw().
    scene.record = True
    process = encoder(OUT_120, 120)
    assert process.stdin is not None
    started = time.monotonic()
    samples: list[np.ndarray] = []
    glass_rows = []
    fragment_rows = []
    import debris
    event_table = np.asarray(world["events"])
    for relative in range(FRAMES):
        physical = HIT + relative
        scene.has_bank = True
        cg = draw(world, scene, physical)
        ids = fourway.decode_ids(scene.mask, scene.cable)
        ids = fourway.add_debris_ids(ids, world, scene, physical)
        result = fourway.composite(
            fourway.grade_plate(fourway.load_plate(relative)), cg, ids
        )
        if relative % 5 == 0:
            samples.append(result)
        process.stdin.write(np.ascontiguousarray(result).tobytes())
        age = (physical - event_table[:, 9]) / 120.0
        live = (age >= 0.0) & (age < event_table[:, 6])
        glass_rows.append(int(np.count_nonzero(live & (event_table[:, 8] == 1))))
        fragments = debris.batch(event_table, physical, world["camvel"][physical])
        fragment_rows.append(0 if fragments is None else int(len(fragments) // 3))
        if relative % 60 == 0:
            print(f"render {relative:03d}/{FRAMES}", flush=True)
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    capture.release()

    # Delivery is a direct every-fifth-sample selection.  No interpolation,
    # optical flow or respeeding is permitted.
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(OUT_120),
        "-vf", "select='not(mod(n,5))',setpts=N/(24*TB)", "-frames:v", "96",
        "-r", "24", "-an", "-c:v", "libx264", "-threads", "3", "-preset", "slow",
        "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT_24),
    ], check=True)
    contact = [0, 14, 17, 25, 35, 41, 55, 71, 83, 95]
    tiles = []
    for index in contact:
        tile = cv.resize(samples[index], (448, 208), interpolation=cv.INTER_AREA)
        cv.putText(tile, f"f{index:02d}  {index / 24:.3f}s", (12, 26),
                   cv.FONT_HERSHEY_SIMPLEX, .64, (10, 225, 255), 2, cv.LINE_AA)
        tiles.append(tile)
    sheet = np.vstack([np.hstack(tiles[i : i + 2]) for i in range(0, len(tiles), 2)])
    cv.imwrite(str(PUBLIC / "review.jpg"), sheet, [cv.IMWRITE_JPEG_QUALITY, 94])
    np.savetxt(
        PUBLIC / "glass.tsv",
        np.column_stack([np.arange(FRAMES), glass_rows, fragment_rows]),
        fmt="%d", delimiter="\t",
        header="frame\tlive_glass_fragments\tlive_all_fragment_triangles",
    )
    report = {
        "schema": "ratchet-locked-side-render-v1",
        "source": "Rivet Taurus physical frames 0-479",
        "native": probe(OUT_120),
        "delivery": probe(OUT_24),
        "frame_selection": "0,5,...,475; no interpolation",
        "damage_zones": {
            "left_exterior_sheet": "frozen after physical frame 81",
            "roof_and_window_pillars": "independent ground-load response retained",
            "opposite_side_road_abrasion": "retained",
        },
        "events": {
            "vault_contact": 72,
            "vault_separation": 81,
            "police_side": 124,
            "roof_contact": 177,
            "police_inverted": 203,
        },
        "maximum_live_glass_fragments": int(max(glass_rows)),
        "maximum_live_fragment_triangles": int(max(fragment_rows)),
        "sha256": {"locked-120.mp4": sha256(OUT_120), "locked.mp4": sha256(OUT_24)},
        "renderer": scene.ctx.info.get("GL_RENDERER", "unknown"),
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (PUBLIC / "render.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    if args.validate:
        print(json.dumps({"native": probe(OUT_120), "delivery": probe(OUT_24)}, indent=2))
    else:
        print(json.dumps(render(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build experiment D from a real Málaga plate and Rivet's physical layers.

The renderer is sampled at native physical indices 0, 5, ..., 475 relative
to the Taurus collision.  The photographic background is never synthesized
or replaced by the CG city.  Only independently masked physical subjects,
cables and small collision fragments are composited over it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
RUNTIME = ROOT / ".runtime/fourway/plate"
PUBLIC = ROOT / "research/2026-12-21-fourway"
OUTPUT = PUBLIC / "outputs/d.mp4"
RIVET_RUNTIME = ROOT / ".runtime/rivet"
RIVET_STAGE = ROOT / "research/2026-12-21-rivet/stage"
PLATES = RIVET_RUNTIME / "city/final/frames"
WIDTH, HEIGHT = 1344, 624
FPS = 24
PHYSICAL_STEP = 5
FRAME_COUNT = 96


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ffprobe(path: Path) -> dict:
    command = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-count_frames", "-show_entries",
        "stream=width,height,avg_frame_rate,nb_read_frames,pix_fmt:format=duration",
        "-of", "json", str(path),
    ]
    return json.loads(subprocess.check_output(command))


def install_measurement_bank(scene: object) -> cv.VideoCapture:
    """Attach the registered photo/3DGS facade pack to Rivet's wall shader."""
    capture = cv.VideoCapture(str(RIVET_RUNTIME / "assets/city.mp4"))
    if not capture.isOpened():
        raise RuntimeError("cannot open Rivet measured facade pack")

    def plate(index: int) -> bytes:
        capture.set(cv.CAP_PROP_POS_FRAMES, index)
        ok, packed = capture.read()
        if not ok:
            raise RuntimeError(f"missing measured facade frame {index}")
        data = cv.resize(
            np.dstack([packed[:312], packed[312:, :, 1]]),
            (WIDTH, HEIGHT),
            interpolation=cv.INTER_LINEAR,
        )
        if data.shape != (HEIGHT, WIDTH, 4):
            raise AssertionError(data.shape)
        return np.ascontiguousarray(data[::-1, :, [2, 1, 0, 3]]).tobytes()

    scene.has_bank = True
    scene.plate = plate
    return capture


def load_plate(index: int) -> np.ndarray:
    path = PLATES / f"{index:04d}.png"
    plate = cv.imread(str(path), cv.IMREAD_UNCHANGED)
    if plate is None:
        raise FileNotFoundError(path)
    if plate.shape[2] == 4:
        plate = plate[:, :, :3]
    if plate.shape[:2] != (HEIGHT, WIDTH):
        plate = cv.resize(plate, (WIDTH, HEIGHT), interpolation=cv.INTER_AREA)
    return plate


def grade_plate(plate: np.ndarray) -> np.ndarray:
    """Match the plate gently to the neutral overcast CG exposure."""
    image = plate.astype(np.float32) / 255.0
    image = np.power(np.clip(image, 0.0, 1.0), 0.82)
    # Lift the underexposed dash-camera source without flattening the sky.
    luminance = cv.cvtColor((image * 255).astype(np.uint8), cv.COLOR_BGR2GRAY)
    lift = cv.GaussianBlur((1.0 - luminance.astype(np.float32) / 255.0), (0, 0), 36)
    image += lift[:, :, None] * 0.075
    # Keep the recorded Málaga colour, but temper its strong blue cast.
    image[:, :, 0] *= 0.95
    image[:, :, 2] *= 1.035
    return np.clip(image * 255.0, 0, 255).astype(np.uint8)


def decode_ids(mask: np.ndarray, cable: np.ndarray) -> np.ndarray:
    """Decode Rivet's 1/3-resolution object pass to the required ID map."""
    raw = np.rint(mask[:, :, 0].astype(np.float32) / 51.0).astype(np.uint8)
    raw[mask[:, :, 1] > 248] = 0
    raw[raw > 5] = 0
    ids = cv.resize(raw, (WIDTH, HEIGHT), interpolation=cv.INTER_NEAREST)
    rope = cv.resize(cable, (WIDTH, HEIGHT), interpolation=cv.INTER_LINEAR)
    # Preserve foreground object ownership where the cable crosses a vehicle.
    ids[(rope > 72) & (ids == 0)] = 5
    return ids


def add_debris_ids(ids: np.ndarray, world: dict, scene: object, physical: int) -> np.ndarray:
    """Project the renderer's physical debris triangles into the other label."""
    import debris

    vertices = debris.batch(world["events"], physical, world["camvel"][physical])
    if vertices is None or len(vertices) < 3:
        return ids
    count = len(vertices) // 3 * 3
    position = vertices[:count, :3]
    homogeneous = np.column_stack([position, np.ones(count, np.float32)]) @ scene.pv.T
    valid = homogeneous[:, 3] > 0.1
    screen = homogeneous[:, :2] / np.maximum(homogeneous[:, 3:4], 0.1)
    screen = screen * np.array([WIDTH * 0.5, -HEIGHT * 0.5]) + np.array([WIDTH * 0.5, HEIGHT * 0.5])
    screen = np.rint(screen).astype(np.int32).reshape(-1, 3, 2)
    valid = valid.reshape(-1, 3).all(axis=1)
    raster = np.zeros((HEIGHT, WIDTH), np.uint8)
    for triangle in screen[valid]:
        if triangle[:, 0].max() < 0 or triangle[:, 0].min() >= WIDTH:
            continue
        if triangle[:, 1].max() < 0 or triangle[:, 1].min() >= HEIGHT:
            continue
        cv.fillConvexPoly(raster, triangle, 255, lineType=cv.LINE_AA)
    # Existing vehicle and vault labels win where depth ordering is ambiguous.
    ids[(raster > 20) & (ids == 0)] = 5
    return ids


def rgba_from_ids(ids: np.ndarray) -> np.ndarray:
    """Generate a stable, lightly antialiased matte from the discrete labels."""
    occupied = (ids > 0).astype(np.uint8) * 255
    # Close subpixel gaps created by the low-resolution ID pass, then feather
    # only the exterior edge.  The discrete ID product remains untouched.
    occupied = cv.morphologyEx(
        occupied, cv.MORPH_CLOSE, cv.getStructuringElement(cv.MORPH_ELLIPSE, (5, 5))
    )
    return cv.GaussianBlur(occupied, (0, 0), 0.85).astype(np.float32) / 255.0


def environment_matte(ids: np.ndarray) -> np.ndarray:
    """Select only sky and facade areas that do not invalidate the road plane."""
    yy, xx = np.mgrid[:HEIGHT, :WIDTH]
    # The boundary follows the physical wall/road seam and converges at the
    # scene's upper-left vanishing point.  The interior is opaque so two
    # incompatible facades can never show through one another.
    boundary = np.clip(224.0 - 0.235 * xx, 88.0, 224.0)
    vertical = np.clip((boundary - yy) / 7.0, 0.0, 1.0)
    # End diagonally in the distant sky and on the existing bridge column.
    # This avoids a vertical image seam cutting through two facades.
    right_edge = 505.0 + np.clip((105.0 - yy) * 0.72, 0.0, 76.0)
    vanish = np.clip((right_edge - xx) / 28.0, 0.0, 1.0)
    matte = vertical * vanish
    # The real plate may never occlude a Rivet subject.  Expand the exclusion
    # to protect antialiased silhouettes, cables and collision fragments.
    occupied = cv.dilate((ids > 0).astype(np.uint8), np.ones((9, 9), np.uint8), iterations=1)
    matte[occupied > 0] = 0.0
    return cv.GaussianBlur(matte.astype(np.float32), (0, 0), 1.25)


def facade_plate(plate: np.ndarray) -> np.ndarray:
    """Reproject only photographed sky, facade and tree canopy into the wall band."""
    yy, xx = np.mgrid[:HEIGHT, :WIDTH].astype(np.float32)
    boundary = np.clip(224.0 - 0.235 * xx, 88.0, 224.0)
    # Source rows below 238 contain recorded traffic and road.  Excluding them
    # prevents source vehicles from floating on the substituted facade.
    map_y = np.clip(yy / np.maximum(boundary, 1.0) * 238.0, 0.0, 238.0)
    map_x = np.clip(xx / 590.0 * 940.0, 0.0, WIDTH - 1.0)
    return cv.remap(plate, map_x, map_y, cv.INTER_LANCZOS4, borderMode=cv.BORDER_REFLECT_101)


def composite(plate: np.ndarray, cg: np.ndarray, ids: np.ndarray) -> np.ndarray:
    """Insert real sky/facades while retaining Rivet's calibrated road response."""
    subject_alpha = rgba_from_ids(ids)
    environment_alpha = environment_matte(ids)
    wall = facade_plate(plate)
    image = cg.astype(np.float32) * (1.0 - environment_alpha[:, :, None])
    image += wall.astype(np.float32) * environment_alpha[:, :, None]
    # Reapply foreground after the environment blend.  Native Rivet shadows,
    # wet-road reflections and scrape marks remain in the calibrated road pass.
    image = image * (1.0 - subject_alpha[:, :, None]) + cg.astype(np.float32) * subject_alpha[:, :, None]
    # Add only photographic microcontrast to the retained physical road.  The
    # low-frequency plate, including source cars and its incompatible horizon,
    # is excluded so no double objects or ghost lane geometry can appear.
    gray = cv.cvtColor(plate, cv.COLOR_BGR2GRAY).astype(np.float32)
    detail = gray - cv.GaussianBlur(gray, (0, 0), 2.4)
    detail = np.clip(detail, -10.0, 10.0)
    yy = np.arange(HEIGHT, dtype=np.float32)[:, None]
    road_weight = np.broadcast_to(
        np.clip((yy - 170.0) / 95.0, 0.0, 1.0) * 0.12,
        (HEIGHT, WIDTH),
    ).copy()
    road_weight *= (ids == 0).astype(np.float32)
    image += detail[:, :, None] * road_weight[:, :, None]
    return np.clip(image, 0, 255).astype(np.uint8)


def contact_sheet(frames: list[np.ndarray], ids: np.ndarray, destination: Path, overlay_ids: bool = False) -> None:
    picks = [0, 14, 29, 41, 55, 71, 83, 95]
    tiles = []
    palette = np.array(
        [[0, 0, 0], [0, 210, 255], [255, 110, 25], [160, 160, 160], [230, 230, 230], [40, 80, 220]],
        np.uint8,
    )
    for index in picks:
        image = frames[index].copy()
        if overlay_ids:
            overlay = palette[ids[index]]
            image = cv.addWeighted(image, 0.84, overlay, 0.16, 0)
        cv.putText(image, f"D f{index:02d} / physical {index * PHYSICAL_STEP:03d}", (20, 36),
                   cv.FONT_HERSHEY_SIMPLEX, 0.8, (20, 230, 255), 2, cv.LINE_AA)
        tiles.append(cv.resize(image, (672, 312), interpolation=cv.INTER_AREA))
    sheet = np.vstack([np.hstack(tiles[row:row + 2]) for row in range(0, len(tiles), 2)])
    cv.imwrite(str(destination), sheet, [cv.IMWRITE_JPEG_QUALITY, 94])


def build() -> dict:
    os.environ.setdefault("RIVET_ASSETS", str(RIVET_RUNTIME))
    os.environ.setdefault("TAURUS", "1")
    os.environ.setdefault("BUCKLE", "1")
    sys.path.insert(0, str(RIVET_STAGE))
    from route import HIT
    from production import draw, init

    RUNTIME.mkdir(parents=True, exist_ok=True)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    world, scene = init(samples=4)
    measurement_capture = install_measurement_bank(scene)
    scene.record = True
    frames: list[np.ndarray] = []
    id_frames: list[np.ndarray] = []
    cg_reference: np.ndarray | None = None
    base_reference: np.ndarray | None = None
    changed_fractions: list[float] = []
    matte_fractions: list[float] = []
    for output_index in range(FRAME_COUNT):
        relative = output_index * PHYSICAL_STEP
        physical = HIT + relative
        scene.has_bank = False
        base = draw(world, scene, physical)
        scene.has_bank = True
        cg = draw(world, scene, physical)
        ids = decode_ids(scene.mask, scene.cable)
        ids = add_debris_ids(ids, world, scene, physical)
        plate = grade_plate(load_plate(relative))
        result = composite(plate, cg, ids)
        delta = cv.absdiff(result, base)
        changed_fractions.append(float(np.mean(delta.max(axis=2) > 5)))
        matte_fractions.append(float(environment_matte(ids).mean()))
        frames.append(result)
        id_frames.append(ids)
        if output_index == 0:
            cg_reference = cg
            base_reference = base
        if output_index % 12 == 0:
            print(f"render {output_index:02d}/{FRAME_COUNT} physical={relative}", flush=True)

    ids_array = np.stack(id_frames).astype(np.uint8)
    if ids_array.shape != (FRAME_COUNT, HEIGHT, WIDTH) or ids_array.dtype != np.uint8:
        raise AssertionError((ids_array.shape, ids_array.dtype))
    np.savez_compressed(RUNTIME / "ids.npz", ids=ids_array)
    # Keep a lossless local sequence for independent visual and motion audits.
    local_frames = RUNTIME / "frames"
    local_frames.mkdir(exist_ok=True)
    for index, frame in enumerate(frames):
        cv.imwrite(str(local_frames / f"{index:04d}.png"), frame, [cv.IMWRITE_PNG_COMPRESSION, 4])
    contact_sheet(frames, ids_array, RUNTIME / "review.jpg")
    contact_sheet(frames, ids_array, RUNTIME / "review-ids.jpg", overlay_ids=True)
    assert cg_reference is not None and base_reference is not None
    cv.imwrite(str(RUNTIME / "cg-reference-0000.jpg"), cg_reference, [cv.IMWRITE_JPEG_QUALITY, 94])
    cv.imwrite(str(RUNTIME / "cg-base-0000.jpg"), base_reference, [cv.IMWRITE_JPEG_QUALITY, 94])

    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-y",
        "-framerate", str(FPS), "-start_number", "0", "-i", str(local_frames / "%04d.png"),
        "-frames:v", str(FRAME_COUNT), "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "14",
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_trc", "bt709",
        "-color_primaries", "bt709", "-movflags", "+faststart",
        "-metadata", "title=Four-way experiment D - real Malaga plate",
        "-metadata", "comment=Malaga Urban Dataset Extract 04, CC BY 4.0, adapted by compositing",
        str(OUTPUT),
    ]
    subprocess.run(command, check=True)
    probe = ffprobe(OUTPUT)
    stream = probe["streams"][0]
    checks = {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "fps": stream["avg_frame_rate"],
        "frames": int(stream["nb_read_frames"]),
        "duration": float(probe["format"]["duration"]),
    }
    expected = {"width": WIDTH, "height": HEIGHT, "fps": "24/1", "frames": FRAME_COUNT, "duration": 4.0}
    if checks != expected:
        raise AssertionError({"actual": checks, "expected": expected})
    unique_ids, counts = np.unique(ids_array, return_counts=True)
    report = {
        "experiment": "D",
        "output": str(OUTPUT.relative_to(ROOT)),
        "sampling": {"first": 0, "last": 475, "step": PHYSICAL_STEP, "native_hz": 120},
        "video": checks,
        "ids": {
            "path": str((RUNTIME / "ids.npz").relative_to(ROOT)),
            "shape": list(ids_array.shape),
            "dtype": str(ids_array.dtype),
            "labels": {"0": "background", "1": "yellow", "2": "blue", "3": "vault", "4": "police", "5": "other"},
            "counts": {str(int(key)): int(value) for key, value in zip(unique_ids, counts)},
        },
        "plate": {
            "first": str((PLATES / "0000.png").relative_to(ROOT)),
            "last": str((PLATES / "0475.png").relative_to(ROOT)),
            "source": "Malaga Urban Dataset Extract 04",
            "license": "CC BY 4.0",
            "url": "https://w3.ual.es/~jlblanco/datasets/malaga-urban-dataset/",
            "method": "registered facade shader, explicit facade matte, road microcontrast only",
            "external_matte_fraction": {
                "minimum": round(min(matte_fractions), 6),
                "mean": round(float(np.mean(matte_fractions)), 6),
                "maximum": round(max(matte_fractions), 6),
            },
            "changed_over_pure_cg_fraction_at_5_levels": {
                "minimum": round(min(changed_fractions), 6),
                "mean": round(float(np.mean(changed_fractions)), 6),
                "maximum": round(max(changed_fractions), 6),
            },
        },
        "renderer": scene.ctx.info.get("GL_RENDERER", "unknown"),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "sha256": {"video": sha256(OUTPUT), "ids": sha256(RUNTIME / "ids.npz")},
    }
    (RUNTIME / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    measurement_capture.release()
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--validate", action="store_true", help="validate an existing render")
    args = parser.parse_args()
    if args.validate:
        ids = np.load(RUNTIME / "ids.npz")["ids"]
        if ids.shape != (FRAME_COUNT, HEIGHT, WIDTH) or ids.dtype != np.uint8:
            raise AssertionError((ids.shape, ids.dtype))
        if set(np.unique(ids)) - set(range(6)):
            raise AssertionError(np.unique(ids))
        print(json.dumps(ffprobe(OUTPUT), indent=2))
        return
    print(json.dumps(build(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

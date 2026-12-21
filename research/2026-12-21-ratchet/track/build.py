#!/usr/bin/env python3
"""Export sparse events and per-object image tracks for the four-second hit.

The authoritative data are Rivet's 120 Hz rigid-body and cable caches.  The
export samples indices 0, 5, ..., 475 relative to the hit, matching experiment
D exactly.  It does not infer motion from generated pixels.
"""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
PUBLIC = ROOT / "research/2026-12-21-ratchet/track"
RUNTIME = ROOT / ".runtime/ratchet/track"
RIVET = ROOT / ".runtime/rivet"
FOURWAY = ROOT / "research/2026-12-21-fourway"
HIT = 6433 * 5
WIDTH, HEIGHT = 1344, 624
FRAMES, SOURCE_HZ, STEP = 96, 120, 5
NAMES = ("gold", "blue", "vault", "police")
ID_LABEL = np.array((1, 2, 3, 4), np.uint8)
EVENT_NAMES = (
    "vault_police_contact", "police_lift", "police_side",
    "roof_contact", "police_inverted",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def unit(vector: np.ndarray) -> np.ndarray:
    return vector / max(float(np.linalg.norm(vector)), 1e-9)


def projection(eye: np.ndarray, aim: np.ndarray, lens: float) -> np.ndarray:
    forward = unit(aim - eye)
    right = unit(np.cross(forward, (0.0, 0.0, 1.0)))
    up = np.cross(right, forward)
    view = np.eye(4, dtype=np.float64)
    view[:3, :3] = (right, up, -forward)
    view[:3, 3] = -view[:3, :3] @ eye
    zoom = 2.0 * lens / 36.0
    matrix = np.array(
        ((zoom, 0, 0, 0), (0, zoom * WIDTH / HEIGHT, 0, 0),
         (0, 0, -1.0008, -0.20008), (0, 0, -1, 0)),
        dtype=np.float64,
    )
    return matrix @ view


def project(points: np.ndarray, matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    homogeneous = np.concatenate((points, np.ones(points.shape[:-1] + (1,))), axis=-1)
    clip = homogeneous @ matrix.T
    valid = clip[..., 3] > 1e-5
    ndc = clip[..., :2] / np.maximum(clip[..., 3, None], 1e-5)
    pixels = np.empty_like(ndc, dtype=np.float32)
    pixels[..., 0] = (ndc[..., 0] * 0.5 + 0.5) * WIDTH
    pixels[..., 1] = (0.5 - ndc[..., 1] * 0.5) * HEIGHT
    valid &= (
        (pixels[..., 0] >= 0) & (pixels[..., 0] < WIDTH)
        & (pixels[..., 1] >= 0) & (pixels[..., 1] < HEIGHT)
    )
    return pixels, valid


def transform(local: np.ndarray, position: np.ndarray, rotation: np.ndarray) -> np.ndarray:
    return local @ rotation.T + position


def mask_boxes(ids: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    boxes = np.full((FRAMES, 4, 4), -1, np.int16)
    centres = np.full((FRAMES, 4, 2), np.nan, np.float32)
    areas = np.zeros((FRAMES, 4), np.int32)
    for frame in range(FRAMES):
        for obj, label in enumerate(ID_LABEL):
            y, x = np.nonzero(ids[frame] == label)
            if not len(x):
                continue
            boxes[frame, obj] = (x.min(), y.min(), x.max() + 1, y.max() + 1)
            centres[frame, obj] = (x.mean(), y.mean())
            areas[frame, obj] = len(x)
    return boxes, centres, areas


def point_visibility(ids: np.ndarray, pixels: np.ndarray, valid: np.ndarray, expected: np.ndarray) -> np.ndarray:
    """Return 0 outside, 1 expected object, 2 another object, 3 unresolved."""
    result = np.zeros(valid.shape, np.uint8)
    for index in np.ndindex(valid.shape):
        if not valid[index]:
            continue
        frame = index[0]
        x, y = np.rint(pixels[index]).astype(int)
        x0, x1 = max(0, x - 3), min(WIDTH, x + 4)
        y0, y1 = max(0, y - 3), min(HEIGHT, y + 4)
        patch = ids[frame, y0:y1, x0:x1]
        wanted = int(expected[index])
        if np.any(patch == wanted):
            result[index] = 1
        elif np.any((patch > 0) & (patch != wanted)):
            result[index] = 2
        else:
            result[index] = 3
    return result


def encode_overlay(source: Path, destination: Path, arrays: dict[str, np.ndarray], events: dict) -> None:
    capture = cv.VideoCapture(str(source))
    if not capture.isOpened():
        raise RuntimeError(f"cannot open {source}")
    command = [
        "ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}", "-r", "24", "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "15", "-threads", "3",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(destination),
    ]
    colours = ((40, 190, 255), (255, 130, 50), (180, 180, 180), (50, 80, 255))
    event_at = {int(round(value / STEP)): name for name, value in events.items() if name in EVENT_NAMES}
    with subprocess.Popen(command, stdin=subprocess.PIPE) as sink:
        assert sink.stdin is not None
        for frame in range(FRAMES):
            ok, image = capture.read()
            if not ok:
                raise RuntimeError(f"missing source frame {frame}")
            for obj, name in enumerate(NAMES):
                box = arrays["bbox_px"][frame, obj]
                if box[0] >= 0:
                    x0, y0, x1, y1 = map(int, box)
                    cv.rectangle(image, (x0, y0), (x1, y1), colours[obj], 2, cv.LINE_AA)
                    cv.putText(image, name, (x0, max(18, y0 - 4)), cv.FONT_HERSHEY_DUPLEX,
                               .55, colours[obj], 1, cv.LINE_AA)
            for rope in range(2):
                points = arrays["rope_px"][frame, rope]
                valid = arrays["rope_valid"][frame, rope]
                for a, b in zip(np.flatnonzero(valid)[:-1], np.flatnonzero(valid)[1:]):
                    if b != a + 1:
                        continue
                    cv.line(image, tuple(np.rint(points[a]).astype(int)),
                            tuple(np.rint(points[b]).astype(int)), (30, 240, 170), 2, cv.LINE_AA)
                for endpoint in arrays["hook_px"][frame, rope]:
                    cv.circle(image, tuple(np.rint(endpoint).astype(int)), 4, (0, 255, 255), -1, cv.LINE_AA)
            for point, colour in zip(arrays["police_keypoints_px"][frame],
                                     ((255, 60, 255), (220, 40, 220), (0, 255, 255),
                                      (0, 255, 255), (0, 190, 255), (0, 190, 255))):
                cv.circle(image, tuple(np.rint(point).astype(int)), 4, colour, -1, cv.LINE_AA)
            title = f"physical {frame * STEP:03d} / {frame / 24:05.3f}s"
            cv.putText(image, title, (14, 27), cv.FONT_HERSHEY_DUPLEX, .68, (245, 245, 245), 2, cv.LINE_AA)
            if frame in event_at:
                cv.putText(image, event_at[frame], (14, 56), cv.FONT_HERSHEY_DUPLEX,
                           .65, (30, 210, 255), 2, cv.LINE_AA)
            sink.stdin.write(image.tobytes())
        sink.stdin.close()
        if sink.wait() != 0:
            raise RuntimeError("overlay encoder failed")
    capture.release()


def build() -> dict:
    PUBLIC.mkdir(parents=True, exist_ok=True)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    paths = np.load(RIVET / "path.npz")
    cameras = np.load(RIVET / "camera.npz")
    ids_path = FOURWAY / "evidence/ids.npz"
    ids = np.load(ids_path)["ids"]
    assert ids.shape == (FRAMES, HEIGHT, WIDTH)
    physical = HIT + np.arange(FRAMES) * STEP
    pos = paths["pos"][physical].copy()
    rot = paths["rot"][physical].copy()
    ropes = paths["rope_points"][physical].copy()
    hooks = paths["hooks"][physical].copy()
    tension = paths["tension"][physical].copy()
    matrices = np.stack([
        projection(cameras["eye"][index], cameras["aim"][index], cameras["lens"][index])
        for index in physical
    ])
    centre_px, centre_valid = zip(*(project(pos[i], matrices[i]) for i in range(FRAMES)))
    centre_px = np.stack(centre_px)
    centre_valid = np.stack(centre_valid)
    rope_px, rope_valid = zip(*(project(ropes[i], matrices[i]) for i in range(FRAMES)))
    rope_px = np.stack(rope_px)
    rope_valid = np.stack(rope_valid)
    hook_px, hook_valid = zip(*(project(hooks[i], matrices[i]) for i in range(FRAMES)))
    hook_px = np.stack(hook_px)
    hook_valid = np.stack(hook_valid)
    bbox, mask_centres, areas = mask_boxes(ids)

    police_local = np.array(
        ((0.0, 0.0, 0.76), (-0.72, 0.0, 0.58),
         (-0.838318, 1.522488, -0.408663), (0.838318, 1.522488, -0.408663),
         (-0.838318, -1.375297, -0.408663), (0.838318, -1.375297, -0.408663)),
        np.float32,
    )
    police_world = np.stack([transform(police_local, pos[i, 3], rot[i, 3]) for i in range(FRAMES)])
    police_px, police_valid = zip(*(project(police_world[i], matrices[i]) for i in range(FRAMES)))
    police_px = np.stack(police_px)
    police_valid = np.stack(police_valid)

    # Cable state. Solver tension is a recorded force. Sag and length are geometric derivatives.
    segments = np.linalg.norm(np.diff(ropes, axis=2), axis=3)
    rope_length = segments.sum(axis=2)
    chord = np.linalg.norm(hooks[:, :, 1] - hooks[:, :, 0], axis=2)
    rope_rest = np.asarray(np.load(RIVET / "world.npz")["rope_rest"], np.float32)
    sag_excess = rope_length - chord
    slack_proxy = np.maximum(0.0, rope_rest[None] - chord)

    expected_rope = np.full(rope_valid.shape, 5, np.uint8)
    rope_visibility = point_visibility(ids, rope_px, rope_valid, expected_rope)
    expected_objects = np.broadcast_to(ID_LABEL[None], centre_valid.shape)
    centre_visibility = point_visibility(ids, centre_px, centre_valid, expected_objects)
    expected_police = np.full(police_valid.shape, 4, np.uint8)
    police_visibility = point_visibility(ids, police_px, police_valid, expected_police)
    world = np.load(RIVET / "world.npz")
    curb_face_x = float(world["curb_face_x"])
    curb_top_z = float(world["curb_top_z"])
    # The two right wheel centres are indices 3 and 5. This signed diagnostic is
    # a keypoint-to-plane distance, not a tyre/curb penetration calculation.
    right_wheels = police_world[:, (3, 5)]
    curb_lateral_keypoint_gap = curb_face_x - right_wheels[:, :, 0]
    curb_vertical_keypoint_gap = right_wheels[:, :, 2] - curb_top_z

    report = json.loads((RIVET / "report.json").read_text())
    events = report["events"]
    event_table = []
    for name in EVENT_NAMES:
        native = int(events[name])
        display = int(round(native / STEP))
        event_table.append((name, native, native / SOURCE_HZ, display, display / 24,
                            display * STEP - native))

    arrays = {
        "physical_frame": physical.astype(np.int32),
        "time_s": (np.arange(FRAMES) / 24).astype(np.float32),
        "object_world": pos.astype(np.float32), "object_rotation": rot.astype(np.float32),
        "object_px": centre_px.astype(np.float32), "object_valid": centre_valid,
        "object_visibility": centre_visibility, "bbox_px": bbox,
        "mask_centroid_px": mask_centres, "mask_area_px": areas,
        "rope_world": ropes.astype(np.float32), "rope_px": rope_px.astype(np.float32),
        "rope_valid": rope_valid, "rope_visibility": rope_visibility,
        "hook_world": hooks.astype(np.float32), "hook_px": hook_px.astype(np.float32),
        "hook_valid": hook_valid, "solver_tension_n": tension.astype(np.float32),
        "rope_length_m": rope_length.astype(np.float32), "rope_chord_m": chord.astype(np.float32),
        "rope_sag_excess_m": sag_excess.astype(np.float32),
        "rope_slack_proxy_m": slack_proxy.astype(np.float32),
        "police_keypoints_world": police_world.astype(np.float32),
        "police_keypoints_px": police_px.astype(np.float32),
        "police_keypoints_valid": police_valid,
        "police_keypoints_visibility": police_visibility,
        "curb_face_x_m": np.asarray(curb_face_x, np.float32),
        "curb_top_z_m": np.asarray(curb_top_z, np.float32),
        "right_wheel_curb_lateral_keypoint_gap_m": curb_lateral_keypoint_gap.astype(np.float32),
        "right_wheel_curb_vertical_keypoint_gap_m": curb_vertical_keypoint_gap.astype(np.float32),
        "camera_matrix": matrices.astype(np.float32),
        "names": np.asarray(NAMES),
        "police_keypoint_names": np.asarray(("roof", "left_impact_proxy", "wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr")),
        "event_names": np.asarray(EVENT_NAMES),
        "event_native_frame": np.asarray([row[1] for row in event_table], np.int16),
        "event_display_frame": np.asarray([row[3] for row in event_table], np.int16),
    }
    np.savez_compressed(PUBLIC / "control.npz", **arrays)

    with (PUBLIC / "control.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("frame", "time_s", "physical_frame", "object", "x_px", "y_px",
                         "bbox_x0", "bbox_y0", "bbox_x1", "bbox_y1", "mask_area_px", "visibility"))
        for frame in range(FRAMES):
            for obj, name in enumerate(NAMES):
                writer.writerow((frame, f"{frame / 24:.6f}", int(physical[frame]), name,
                                 f"{centre_px[frame, obj, 0]:.3f}", f"{centre_px[frame, obj, 1]:.3f}",
                                 *bbox[frame, obj].tolist(), int(areas[frame, obj]),
                                 int(centre_visibility[frame, obj])))
    with (PUBLIC / "cables.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("frame", "time_s", "cable", "tension_n_solver", "chord_m", "curve_length_m",
                         "sag_excess_m", "slack_proxy_m", "pickup_x_px", "pickup_y_px", "vault_x_px", "vault_y_px"))
        for frame in range(FRAMES):
            for cable in range(2):
                writer.writerow((frame, f"{frame / 24:.6f}", cable,
                                 f"{tension[frame, cable]:.3f}", f"{chord[frame, cable]:.6f}",
                                 f"{rope_length[frame, cable]:.6f}", f"{sag_excess[frame, cable]:.6f}",
                                 f"{slack_proxy[frame, cable]:.6f}",
                                 *[f"{value:.3f}" for value in hook_px[frame, cable].reshape(-1)]))
    with (PUBLIC / "events.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("event", "native_frame_120hz", "native_time_s", "nearest_frame_24hz",
                         "display_time_s", "rounding_error_native_frames"))
        writer.writerows(event_table)

    encode_overlay(FOURWAY / "outputs/d.mp4", PUBLIC / "track-overlay.mp4", arrays, events)
    summary = {
        "schema": "ratchet-object-control-v1", "frames": FRAMES, "width": WIDTH, "height": HEIGHT,
        "fps": 24, "source_hz": SOURCE_HZ, "physical_step": STEP,
        "source": {
            "path": ".runtime/rivet/path.npz", "sha256": sha256(RIVET / "path.npz"),
            "camera_sha256": sha256(RIVET / "camera.npz"), "ids_sha256": sha256(ids_path),
        },
        "event_rounding_max_native_frames": max(abs(row[-1]) for row in event_table),
        "object_visible_mask_fraction": {
            name: float(np.count_nonzero(areas[:, obj]) / FRAMES) for obj, name in enumerate(NAMES)
        },
        "cable": {
            "tension_source": "Rivet solver cache, newtons",
            "slack_proxy": "max(0, rest length - endpoint chord); derived, not a force measurement",
            "tension_range_n": [float(tension.min()), float(tension.max())],
            "slack_proxy_range_m": [float(slack_proxy.min()), float(slack_proxy.max())],
            "visible_sample_fraction": float(np.mean(rope_visibility == 1)),
        },
        "visibility_codes": {"0": "outside frame", "1": "expected ID nearby", "2": "covered by another ID", "3": "unresolved/subpixel"},
        "curb_gap_note": "right-wheel centre to curb planes; diagnostic only, excludes tyre radius and contact patch",
        "outputs": {},
    }
    for name in ("control.npz", "control.csv", "cables.csv", "events.csv", "track-overlay.mp4"):
        summary["outputs"][name] = sha256(PUBLIC / name)
    (PUBLIC / "manifest.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))

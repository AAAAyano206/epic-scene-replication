#!/usr/bin/env python3
"""Continuous 120 Hz pursuit camera and licensed photographic plates.

Coordinate conventions
----------------------
The physics world is right-handed with +X right, +Y forward and +Z up.
``sample`` returns an OpenCV world-to-camera transform. Camera +X points to
image right, +Y points down and +Z points forward. Therefore
``camera_point = R @ world_point + t`` and ``pixel ~ K @ camera_point``.

The full-frame plates come from the Málaga Urban Dataset Extract 04. They do
not contain the project stunt or its accident vehicles. The source is released
under CC BY 4.0. Keep this attribution with any published derivative:

  The Málaga Urban Dataset, Blanco-Claraco, Moreno-Dueñas and
  González-Jiménez, CC BY 4.0.

The plate is a registered photographic fallback. It is not a novel-view 3DGS
render. Its measured source lens and this virtual camera share intrinsics and
a level road horizon, but lateral novel-view parallax remains an approximation.
"""

from __future__ import annotations

from functools import lru_cache
import argparse
import hashlib
import json
import os
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
STATES = ROOT / "research/2026-12-23-spindle/free/evidence/states.csv"
DATASET = Path(os.environ.get(
    "REBAR_MALAGA_DATASET",
    ROOT
    / ".runtime/rivet/city/malaga/malaga-urban-dataset-extract-04/"
    "malaga-urban-dataset-extract-04_rectified_800x600_Images",
)).expanduser()
ASPHALT = (
    ROOT / "research/2026-12-17-twinspan/street/assets/asphalt_01_diff_2k.jpg"
)
CONCRETE = (
    ROOT / "research/2026-12-17-twinspan/street/assets/concrete_tile_facade_diff_2k.jpg"
)
RUNTIME = Path(os.environ.get(
    "REBAR_LENS_RUNTIME", ROOT / ".runtime/rebar/lens"
)).expanduser()

WIDTH, HEIGHT = 1344, 624
PHYSICS_HZ = 120
OUTPUT_HZ = 24
FRAME_COUNT = 96
TICK_COUNT = 480
SOURCE_FIRST = 549
SOURCE_LAST = SOURCE_FIRST + FRAME_COUNT - 1

# Source calibration from the rectified Málaga stereo sequence. We crop a
# 800 x 371 region and resize it to 1344 x 624, preserving square pixels.
SOURCE_FX_PX = 621.18428
SOURCE_WIDTH, SOURCE_HEIGHT = 800, 600
CROP_TOP, CROP_HEIGHT = 118, 371
SCALE = WIDTH / SOURCE_WIDTH
FOCAL_PX = SOURCE_FX_PX * SCALE
K = np.array(
    [[FOCAL_PX, 0.0, WIDTH * 0.5],
     [0.0, FOCAL_PX, (SOURCE_HEIGHT * 0.5 - CROP_TOP) * SCALE],
     [0.0, 0.0, 1.0]],
    dtype=np.float64,
)

LICENSE = {
    "source": "Málaga Urban Dataset Extract 04 rectified stereo",
    "authors": "Blanco-Claraco, Moreno-Dueñas and González-Jiménez",
    "license": "CC BY 4.0",
    "classification": "registered photographic facades plus projected photographic road, not 3DGS",
    "road_source": "Poly Haven Asphalt 01, CC0",
    "sidewalk_source": "Poly Haven Concrete Tile Facade, CC0",
    "source_frames": [SOURCE_FIRST, SOURCE_LAST],
    "source_rate_hz": 20,
    "output_rate_hz": OUTPUT_HZ,
    "retime": "96 consecutive photographs played at 24 fps; no interpolation",
}


def _unit(vector: np.ndarray) -> np.ndarray:
    length = float(np.linalg.norm(vector))
    if not np.isfinite(length) or length < 1.0e-9:
        raise ValueError("degenerate direction")
    return vector / length


def _smooth(values: np.ndarray, radius: int) -> np.ndarray:
    """Symmetric Hann smoothing with reflected boundaries."""
    if radius <= 0:
        return values.copy()
    kernel = np.hanning(2 * radius + 1)
    kernel /= kernel.sum()
    padded = np.pad(values, ((radius, radius), (0, 0)), mode="reflect")
    return np.column_stack(
        [np.convolve(padded[:, column], kernel, mode="valid")
         for column in range(values.shape[1])]
    )


@lru_cache(maxsize=1)
def _rig() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    states = np.genfromtxt(STATES, delimiter=",", names=True).view(np.recarray)
    if len(states) != TICK_COUNT:
        raise ValueError(f"expected {TICK_COUNT} states, received {len(states)}")

    car = np.column_stack((states.x, states.y, states.z))
    vault = np.column_stack((states.bx, states.by, states.bz))

    # Follow road motion rather than body roll. The left-rear offset keeps the
    # damaged -X door visible while the vault moves into the upper distance.
    # The long temporal filter behaves like a real pursuit arm, and prevents a
    # collision impulse from turning into artificial camera jitter.
    centre = _smooth(car, 10)
    # The source street's longitudinal vanishing point is close to the image
    # centre. Keep the pursuit optical axis parallel to the road while placing
    # the subject on the right third. This avoids a telltale mismatch between
    # the photographed lane lines and a diagonally rendered vehicle.
    lateral_offset = -2.00
    eye = centre + np.array([lateral_offset, -7.60, 0.69])
    eye[:, 2] = 1.45

    # Ease the camera a little farther back during the rollover so the raised
    # left door, roof strike and four wheels stay inside one uncut frame.
    u = np.clip((np.arange(TICK_COUNT) - 132.0) / 102.0, 0.0, 1.0)
    ease = u * u * (3.0 - 2.0 * u)
    eye[:, 1] -= 0.72 * ease

    # Keep the car as the principal subject. A small forward bias makes the
    # separating vault legible but never lets it pull the lens off the roof hit.
    gap = np.maximum(vault[:, 1] - car[:, 1], 0.0)
    forward_bias = 1.05 + 0.055 * np.minimum(gap, 8.0)
    aim = centre.copy()
    aim[:, 0] += lateral_offset
    aim[:, 1] += 0.72 * forward_bias
    aim[:, 2] = 1.12 - 0.10 * ease

    rotations = np.empty((TICK_COUNT, 3, 3), dtype=np.float64)
    translations = np.empty((TICK_COUNT, 3), dtype=np.float64)
    up = np.array([0.0, 0.0, 1.0])
    for tick in range(TICK_COUNT):
        forward = _unit(aim[tick] - eye[tick])
        right = _unit(np.cross(forward, up))
        down = _unit(np.cross(forward, right))
        rotation = np.vstack((right, down, forward))
        if np.linalg.det(rotation) < 0.999999:
            raise ValueError((tick, np.linalg.det(rotation)))
        rotations[tick] = rotation
        translations[tick] = -rotation @ eye[tick]
    return eye, aim, rotations, translations, np.repeat(K[None], TICK_COUNT, axis=0)


def sample(tick: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return ``K, R, t, eye`` for a physics tick in ``0..479``.

    Returned arrays are copies so render workers cannot mutate the cached rig.
    """
    if not isinstance(tick, (int, np.integer)) or not 0 <= int(tick) < TICK_COUNT:
        raise IndexError(tick)
    eye, _aim, rotations, translations, intrinsics = _rig()
    i = int(tick)
    return (
        intrinsics[i].copy(), rotations[i].copy(),
        translations[i].copy(), eye[i].copy(),
    )


def project(points: np.ndarray, tick: int) -> tuple[np.ndarray, np.ndarray]:
    """Project world points, returning pixels and positive camera depth."""
    world = np.asarray(points, dtype=np.float64)
    if world.shape[-1] != 3:
        raise ValueError(world.shape)
    K_i, rotation, translation, _eye = sample(tick)
    camera = world.reshape(-1, 3) @ rotation.T + translation
    depth = camera[:, 2]
    pixels = camera @ K_i.T
    pixels = pixels[:, :2] / np.maximum(depth[:, None], 1.0e-8)
    return pixels.reshape(world.shape[:-1] + (2,)), depth.reshape(world.shape[:-1])


def _source_path(frame: int) -> Path:
    files = sorted(DATASET.glob("*_left.jpg"))
    if len(files) != 645:
        raise FileNotFoundError(
            f"expected 645 Málaga left images below {DATASET}, found {len(files)}"
        )
    return files[SOURCE_FIRST + frame]


def _wet_grade(image: np.ndarray, frame: int) -> np.ndarray:
    """Make one full photographic plate share Light's cool wet-day palette."""
    colour = image.astype(np.float32) / 255.0
    # Compress the sunny blue response without crushing photographic texture.
    grey = cv.cvtColor(colour, cv.COLOR_BGR2GRAY)[..., None]
    colour = grey + (colour - grey) * 0.70
    colour *= np.float32([0.94, 0.96, 0.91])
    colour = np.power(np.clip(colour, 0.0, 1.0), 1.07)

    return np.clip(colour * 255.0 + 0.5, 0, 255).astype(np.uint8)


@lru_cache(maxsize=1)
def _asphalt() -> np.ndarray:
    texture = cv.imread(str(ASPHALT), cv.IMREAD_COLOR)
    if texture is None or texture.shape != (2048, 2048, 3):
        raise FileNotFoundError(ASPHALT)
    return texture


@lru_cache(maxsize=1)
def _concrete() -> np.ndarray:
    texture = cv.imread(str(CONCRETE), cv.IMREAD_COLOR)
    if texture is None or texture.shape != (2048, 2048, 3):
        raise FileNotFoundError(CONCRETE)
    return texture


def _road_plane(backdrop: np.ndarray, frame: int, tick=None) -> np.ndarray:
    """Replace the near ground with one camera-matched photographic plane.

    The ray intersection is computed from the exact K/R/t returned by
    ``sample``. This is why a vehicle resting at world Z=0 cannot float above
    the visible pavement. The far buildings remain original photographs.
    """
    dynamic=tick is not None
    if tick is None: tick = frame * 5
    intrinsic, rotation, _translation, eye = sample(tick)
    yy, xx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float64)
    pixels = np.stack((xx, yy, np.ones_like(xx)), axis=-1)
    camera_rays = pixels @ np.linalg.inv(intrinsic).T
    world_rays = camera_rays @ rotation
    denominator = world_rays[..., 2]
    distance = -eye[2] / np.minimum(denominator, -1.0e-8)
    ground = eye + world_rays * distance[..., None]
    valid = (denominator < -1.0e-5) & (distance > 0.0) & (distance < 165.0)

    # Poly Haven's CC0 asphalt photograph is projected in metres, so the
    # surface moves with the 120 Hz camera instead of sticking to screen space.
    texture = _asphalt()
    texel_per_metre = 2048.0 / 7.2
    map_x = np.mod(ground[..., 0] * texel_per_metre, 2048.0).astype(np.float32)
    map_y = np.mod(ground[..., 1] * texel_per_metre, 2048.0).astype(np.float32)
    road = cv.remap(texture, map_x, map_y, cv.INTER_LINEAR,
                    borderMode=cv.BORDER_WRAP).astype(np.float32)
    pavement = cv.remap(
        _concrete(), np.mod(ground[..., 0] * 420.0, 2048.0).astype(np.float32),
        np.mod(ground[..., 1] * 420.0, 2048.0).astype(np.float32),
        cv.INTER_LINEAR, borderMode=cv.BORDER_WRAP,
    ).astype(np.float32)

    road_centre = 4.55
    road_half_width = 7.35
    lateral = np.abs(ground[..., 0] - road_centre)
    sidewalk = lateral > road_half_width
    road[sidewalk] = pavement[sidewalk] * np.float32([0.62, 0.64, 0.65])
    curb = np.abs(lateral - road_half_width) < 0.19
    road[curb & valid] = np.float32([128, 131, 130])

    # Longitudinal lane boundaries are world-space measurements. Short dashed
    # segments and a dim wet shoulder provide scale without introducing cars,
    # trees, or any foreground object from the source photograph.
    lane_centres = np.array([1.15, 4.55, 7.95])
    line_distance = np.min(
        np.abs(ground[..., 0, None] - lane_centres[None, None]), axis=2
    )
    dash = np.mod(ground[..., 1] + 1.7, 8.0) < 4.4
    marking = (line_distance < 0.075) & dash & valid
    road[marking] = road[marking] * 0.28 + np.float32([199, 205, 202]) * 0.72

    # Cool, dark, wet asphalt. Reflected facade colour is deliberately broad
    # and low-frequency, while all geometric edges remain in the road texture.
    # Remove the source asphalt's warm brown cast. Light uses a deep cool-grey
    # road whose blue channel remains slightly higher than its red channel.
    luminance = cv.cvtColor(np.clip(road, 0, 255).astype(np.uint8),
                            cv.COLOR_BGR2GRAY).astype(np.float32)
    cool = luminance[..., None] * np.float32([0.73, 0.68, 0.63])
    road = cool * 0.82 + road * np.float32([0.18, 0.16, 0.14])
    broad = cv.GaussianBlur(backdrop, (13, 61), 0).astype(np.float32)
    mirror_y = np.clip(2 * K[1, 2] - yy, 0, HEIGHT - 1).astype(np.float32)
    reflection = cv.remap(broad, xx.astype(np.float32), mirror_y,
                          cv.INTER_LINEAR, borderMode=cv.BORDER_REFLECT_101)
    incidence = np.clip((yy - K[1, 2]) / (HEIGHT - K[1, 2]), 0.0, 1.0)
    road += reflection * (0.045 + 0.055 * incidence[..., None])
    road = cv.GaussianBlur(np.clip(road, 0, 255), (3, 3), 0.52).astype(np.uint8)

    # Feather only near the far horizon. The rest is owned wholly by the road
    # plane, removing the source sequence's parked cars and low trees.
    alpha = cv.GaussianBlur(valid.astype(np.float32), (0, 0), 6.5)
    if dynamic:
        # Pitch-reproject the far-field street photograph around its optical centre.
        horizon=intrinsic[1,2]+intrinsic[1,1]*rotation[2,2]/max(.5,-rotation[1,2])
        far=cv.warpAffine(backdrop, np.float32([[1,0,0],[0,1,min(0.,horizon-315.)]]),
                          (WIDTH,HEIGHT), borderMode=cv.BORDER_REPLICATE)
        # Keep the real shoulder visible beyond the modelled curb.
        edgeweight=np.clip((road_half_width+1.40-lateral)/1.28,0.,1.)
        alpha*=edgeweight.astype(np.float32)
        backdrop=far
    output = backdrop.astype(np.float32)
    output += (road.astype(np.float32) - output) * alpha[..., None]
    output = np.clip(output + 0.5, 0, 255).astype(np.uint8)

    # Perspective curb and low safety rails join the full street plate to the
    # real facades. They are projected from world coordinates with the same
    # camera as the stunt, so no horizontal cut remains at the road edge.
    y0 = float(eye[1] - 6.0)
    y1 = float(eye[1] + 125.0)
    for edge in (road_centre - road_half_width, road_centre + road_half_width):
        line = np.column_stack((np.full(90, edge), np.linspace(y0, y1, 90),
                                np.full(90, 0.12)))
        rail = line.copy();rail[:, 2] = 0.72
        for points, colour, width in ((line, (136, 140, 140), 5),
                                      (rail, (104, 111, 113), 3)):
            uv, depth = project(points, tick)
            keep = depth > 0
            cv.polylines(output, [np.rint(uv[keep]).astype(np.int32)], False,
                         colour, width, cv.LINE_AA)
        for y_world in np.arange(np.floor(y0 / 6.0) * 6.0, y1, 6.0):
            post = np.array([[edge, y_world, 0.10],
                             [edge, y_world, 0.74]])
            uv, depth = project(post, tick)
            if np.all(depth > 0):
                cv.line(output, tuple(np.rint(uv[0]).astype(int)),
                        tuple(np.rint(uv[1]).astype(int)),
                        (91, 98, 101), 3, cv.LINE_AA)
    return output


@lru_cache(maxsize=12)
def plate(frame: int, tick=None) -> np.ndarray:
    """Return a full-frame BGR uint8 photographic plate for ``0..95``."""
    if not isinstance(frame, (int, np.integer)) or not 0 <= int(frame) < FRAME_COUNT:
        raise IndexError(frame)
    i = int(frame)
    source = cv.imread(str(_source_path(i)), cv.IMREAD_COLOR)
    if source is None or source.shape != (SOURCE_HEIGHT, SOURCE_WIDTH, 3):
        raise ValueError((_source_path(i), None if source is None else source.shape))
    crop = source[CROP_TOP:CROP_TOP + CROP_HEIGHT]
    resized = cv.resize(crop, (WIDTH, HEIGHT), interpolation=cv.INTER_LANCZOS4)
    return _road_plane(_wet_grade(resized, i), i, tick)


def _corners(centre: np.ndarray, half: tuple[float, float, float]) -> np.ndarray:
    x, y, z = half
    return centre + np.array(
        [[a * x, b * y, c * z]
         for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)],
        dtype=np.float64,
    )


def validate() -> dict[str, object]:
    """Check continuity and screen coverage for the car and the vault."""
    states = np.genfromtxt(STATES, delimiter=",", names=True).view(np.recarray)
    eye, aim, rotations, translations, _intrinsics = _rig()
    orthogonality = np.max(
        np.abs(rotations @ np.transpose(rotations, (0, 2, 1)) - np.eye(3))
    )
    eye_step = np.linalg.norm(np.diff(eye, axis=0), axis=1)
    aim_step = np.linalg.norm(np.diff(aim, axis=0), axis=1)
    car_boxes, vault_boxes, overlap = [], [], []
    for frame in range(FRAME_COUNT):
        tick = frame * 5
        car = _corners(
            np.array([states.x[tick], states.y[tick], states.z[tick]]),
            (1.08, 2.35, 0.78),
        )
        vault = _corners(
            np.array([states.bx[tick], states.by[tick], states.bz[tick]]),
            (1.7, 1.7, 1.52),
        )
        a, az = project(car, tick)
        b, bz = project(vault, tick)
        if np.min(az) <= 0 or np.min(bz) <= 0:
            raise ValueError((frame, float(np.min(az)), float(np.min(bz))))
        box_a = [float(a[:, 0].min()), float(a[:, 1].min()),
                 float(a[:, 0].max()), float(a[:, 1].max())]
        box_b = [float(b[:, 0].min()), float(b[:, 1].min()),
                 float(b[:, 0].max()), float(b[:, 1].max())]
        car_boxes.append(box_a)
        vault_boxes.append(box_b)
        ix = max(0.0, min(box_a[2], box_b[2]) - max(box_a[0], box_b[0]))
        iy = max(0.0, min(box_a[3], box_b[3]) - max(box_a[1], box_b[1]))
        overlap.append(ix * iy / max(1.0, (box_a[2] - box_a[0]) * (box_a[3] - box_a[1])))

    report = {
        "schema": "rebar-lens-v1",
        "world_axes": "+X right, +Y forward, +Z up",
        "opencv_camera_axes": "+X image right, +Y down, +Z forward",
        "resolution": [WIDTH, HEIGHT],
        "physics_hz": PHYSICS_HZ,
        "output_hz": OUTPUT_HZ,
        "tick_count": TICK_COUNT,
        "frame_count": FRAME_COUNT,
        "K": K.tolist(),
        "max_eye_step_m_at_120hz": float(eye_step.max()),
        "max_aim_step_m_at_120hz": float(aim_step.max()),
        "rotation_orthogonality_error": float(orthogonality),
        "car_bounds_px": {
            "min_x": float(np.min(np.asarray(car_boxes)[:, 0])),
            "min_y": float(np.min(np.asarray(car_boxes)[:, 1])),
            "max_x": float(np.max(np.asarray(car_boxes)[:, 2])),
            "max_y": float(np.max(np.asarray(car_boxes)[:, 3])),
        },
        "vault_bounds_px": {
            "min_x": float(np.min(np.asarray(vault_boxes)[:, 0])),
            "min_y": float(np.min(np.asarray(vault_boxes)[:, 1])),
            "max_x": float(np.max(np.asarray(vault_boxes)[:, 2])),
            "max_y": float(np.max(np.asarray(vault_boxes)[:, 3])),
        },
        "vault_car_overlap_ratio": {
            "max": float(np.max(overlap)),
            "after_roof_contact_max": float(np.max(overlap[40:])),
        },
        "license": LICENSE,
    }
    if report["vault_car_overlap_ratio"]["after_roof_contact_max"] > 0.08:
        raise ValueError(report["vault_car_overlap_ratio"])
    return report


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build_preview() -> None:
    """Write reproducible camera evidence and the complete clean plate movie."""
    RUNTIME.mkdir(parents=True, exist_ok=True)
    eye, aim, rotations, translations, intrinsics = _rig()
    table = np.column_stack(
        (np.arange(TICK_COUNT), eye, aim, rotations.reshape(TICK_COUNT, 9),
         translations, intrinsics[:, 0, 0], intrinsics[:, 0, 2], intrinsics[:, 1, 2])
    )
    header = (
        "tick eye_x eye_y eye_z aim_x aim_y aim_z "
        "r00 r01 r02 r10 r11 r12 r20 r21 r22 tx ty tz fx cx cy"
    )
    np.savetxt(RUNTIME / "camera.tsv", table, fmt=["%d"] + ["%.8f"] * 21,
               delimiter="\t", header=header)

    writer = cv.VideoWriter(
        str(RUNTIME / "plate.mp4"), cv.VideoWriter_fourcc(*"avc1"),
        OUTPUT_HZ, (WIDTH, HEIGHT),
    )
    if not writer.isOpened():
        writer = cv.VideoWriter(
            str(RUNTIME / "plate.mp4"), cv.VideoWriter_fourcc(*"mp4v"),
            OUTPUT_HZ, (WIDTH, HEIGHT),
        )
    if not writer.isOpened():
        raise RuntimeError("OpenCV could not open a video writer")
    contact = []
    for frame in range(FRAME_COUNT):
        image = plate(frame)
        writer.write(image)
        if frame in (0, 24, 39, 48, 64, 95):
            cv.imwrite(str(RUNTIME / f"plate-{frame:02d}.jpg"), image,
                       [cv.IMWRITE_JPEG_QUALITY, 95])
            contact.append(image)
    writer.release()
    cv.imwrite(str(RUNTIME / "contact-sheet.jpg"), np.vstack(contact),
               [cv.IMWRITE_JPEG_QUALITY, 94])

    report = validate()
    report["camera_sha256"] = _sha256(RUNTIME / "camera.tsv")
    report["plate_sha256"] = _sha256(RUNTIME / "plate.mp4")
    (RUNTIME / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    )
    (RUNTIME / "attribution.txt").write_text(
        "The Málaga Urban Dataset, Blanco-Claraco, Moreno-Dueñas and "
        "González-Jiménez, CC BY 4.0.\n"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-preview", action="store_true")
    arguments = parser.parse_args()
    if arguments.build_preview:
        build_preview()
    else:
        print(json.dumps(validate(), indent=2, ensure_ascii=False))

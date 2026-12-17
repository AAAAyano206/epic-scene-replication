"""Cycles pass and projection-jitter helpers for the switchyard DLSS render.

Import this module from the shot renderer.  It deliberately does not render a
scene or change animation state.  The caller remains responsible for applying
the physical state before calling ``apply_frame``.
"""

from __future__ import annotations

import json
from pathlib import Path


INPUT_WIDTH = 1280
INPUT_HEIGHT = 560
OUTPUT_WIDTH = 1920
OUTPUT_HEIGHT = 840


def halton(index: int, base: int) -> float:
    """Return a centered Halton sample in the half-open interval [-.5, .5)."""
    if index < 1:
        raise ValueError("Halton indices start at one")
    factor = 1.0
    value = 0.0
    while index:
        factor /= base
        value += factor * (index % base)
        index //= base
    return value - 0.5


def sample_offset(frame: int, shot_start: int, phases: int = 8) -> tuple[float, float]:
    """Get the deterministic subpixel sample for a frame within one shot."""
    if frame < shot_start:
        raise ValueError("frame precedes shot start")
    phase = 1 + (frame - shot_start) % phases
    return halton(phase, 2), halton(phase, 3)


def configure(scene, width: int = INPUT_WIDTH, height: int = INPUT_HEIGHT) -> None:
    """Configure a Cycles scene to write linear multilayer EXR inputs.

    Motion blur must be added after DLSS.  Feeding blurred color with a sharp
    depth and vector pass creates invalid temporal correspondences.
    """
    if scene.render.engine != "CYCLES":
        raise ValueError("DLSS pass capture requires Cycles")
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.use_motion_blur = False
    scene.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "32"
    scene.render.image_settings.exr_codec = "ZIP"
    for layer in scene.view_layers:
        layer.use_pass_z = True
        layer.use_pass_vector = True


def apply_frame(scene, frame: int, shot_start: int) -> dict:
    """Apply camera projection jitter and return the frame metadata record.

    Blender camera shift uses the horizontal view factor for both axes in a
    landscape, horizontal-fit camera.  Fixing sensor fit avoids an AUTO change
    if the output aspect ratio is edited later.
    """
    if scene.camera is None or scene.camera.type != "CAMERA":
        raise ValueError("scene has no perspective camera")
    camera = scene.camera.data
    if camera.type != "PERSP":
        raise ValueError("only perspective cameras are supported")
    camera.sensor_fit = "HORIZONTAL"
    if "dlss_base_shift_x" not in camera:
        camera["dlss_base_shift_x"] = float(camera.shift_x)
        camera["dlss_base_shift_y"] = float(camera.shift_y)
    jx, jy = sample_offset(frame, shot_start)
    camera.shift_x = float(camera["dlss_base_shift_x"]) + jx / scene.render.resolution_x
    camera.shift_y = float(camera["dlss_base_shift_y"]) + jy / scene.render.resolution_x
    return {
        "frame": frame,
        "stem": f"{frame:06d}",
        "sample_offset": [jx, jy],
        "ngx_jitter": [-jx, -jy],
        "reset": frame == shot_start,
        "clip_start": float(camera.clip_start),
        "clip_end": float(camera.clip_end),
        "lens_mm": float(camera.lens),
        "sensor_width_mm": float(camera.sensor_width),
        "sensor_fit": camera.sensor_fit,
    }


def write_metadata(path: str | Path, *, fps: int, frames: list[dict]) -> None:
    """Write the exchange manifest consumed by ``pack_exr.py``."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    payload = {
        "schema": 1,
        "width": INPUT_WIDTH,
        "height": INPUT_HEIGHT,
        "output_width": OUTPUT_WIDTH,
        "output_height": OUTPUT_HEIGHT,
        "fps": fps,
        "color_space": "scene_linear",
        "motion_blur": False,
        "vector_source": "blender_cycles_vector_rg_previous_to_current",
        "frames": frames,
    }
    Path(path).write_text(json.dumps(payload, indent=2) + "\n")

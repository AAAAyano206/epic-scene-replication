"""Apply the shot's Blender AgX view transform to linear NGX half-float output."""

from __future__ import annotations

import os
import json
import sys
from pathlib import Path

import bpy
import numpy as np


def main() -> None:
    try:
        marker = sys.argv.index("--")
        root = Path(sys.argv[marker + 1]).resolve()
        destination = Path(sys.argv[marker + 2]).resolve()
    except (ValueError, IndexError) as error:
        raise SystemExit("blender -b --python grade_blender.py -- INPUT_DIR OUTPUT_DIR") from error
    meta = json.loads((root / "input.json").read_text())
    width, height = int(meta["output_width"]), int(meta["output_height"])
    destination.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    jpeg = bool(os.getenv("JPEG"))
    scene.render.image_settings.file_format = "JPEG" if jpeg else "PNG"
    scene.render.image_settings.quality = 98
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = float(os.getenv("EV", ".94"))
    image = bpy.data.images.new("DLSS linear", width=width, height=height, alpha=True, float_buffer=True)
    expected = width * height * 4
    for frame in meta["frames"]:
        stem = frame["stem"]
        pixels = np.fromfile(root / f"{stem}.out", dtype="<f2").astype(np.float32)
        if pixels.size != expected or not np.isfinite(pixels).all():
            raise ValueError(f"invalid NGX output {stem}.out")
        # NGX plane rows and OpenEXR arrays are top to bottom.  Blender Image
        # pixels are bottom to top, so direct assignment would invert the film.
        pixels = pixels.reshape(height, width, 4)[::-1].reshape(-1)
        image.pixels.foreach_set(pixels)
        image.filepath_raw = str(destination / (f"{int(stem):04d}.jpg" if jpeg else f"{stem}.png"))
        image.save_render(image.filepath_raw, scene=scene)
        print("AGX", stem, flush=True)


if __name__ == "__main__":
    main()

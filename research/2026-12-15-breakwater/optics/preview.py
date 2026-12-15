"""Small camera/material probe. This is not a delivery render."""

import json, time
from pathlib import Path
import bpy

HERE = Path(__file__).resolve().parent
OUT = HERE / "preview"
OUT.mkdir(parents=True, exist_ok=True)
s = bpy.context.scene
s.render.engine = "BLENDER_EEVEE_NEXT"
s.render.resolution_x = 640
s.render.resolution_y = 320
s.render.resolution_percentage = 100
s.render.image_settings.file_format = "JPEG"
s.render.image_settings.quality = 92
rows = []
for camera in ("main", "wheel", "structure", "overhead"):
    s.camera = bpy.data.objects["CAM " + camera]
    for frame in (79, 97, 105, 121, 145, 193):
        output = OUT / f"{camera}-{frame:04d}.jpg"
        s.frame_set(frame)
        s.render.filepath = str(output.resolve())
        started = time.monotonic()
        bpy.ops.render.render(write_still=True)
        rows.append({"camera": camera, "frame": frame, "seconds": round(time.monotonic() - started, 3)})
        print(camera, frame, rows[-1]["seconds"], flush=True)
(OUT / "receipt.json").write_text(json.dumps(rows, indent=2) + "\n")

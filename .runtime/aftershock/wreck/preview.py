from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / ".runtime/aftershock/wreck/preview"
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(ROOT / ".runtime/aftershock/wreck/wreck.blend"))
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x = 480
scene.render.resolution_y = 216
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.film_transparent = False
scene.render.image_settings.color_mode = "RGB"
cuts = [
    (0, 30, "avenue"),
    (30, 55, "lead"),
    (55, 77, "hunt"),
    (77, 105, "gap"),
    (105, 128, "choice"),
    (128, 157, "crush"),
    (157, 180, "closing"),
    (180, 207, "shunt"),
    (207, 229, "pivot"),
    (229, 259, "roof"),
    (259, 290, "bounce"),
]
for film in (149, 188, 218, 243, 275):
    camera = next(name for start, end, name in cuts if start <= film < end)
    scene.camera = bpy.data.objects["CAM • Pier / " + camera]
    scene.frame_set(film + 1)
    scene.render.filepath = str(OUT / f"{film:04d}.png")
    bpy.ops.render.render(write_still=True)
    print(film, camera, flush=True)

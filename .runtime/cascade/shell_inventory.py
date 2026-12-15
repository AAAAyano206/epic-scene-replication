from pathlib import Path

import bpy

bpy.ops.wm.open_mainfile(filepath=str(Path(__file__).resolve().parents[2] / "research/2026-12-14-harbor-aftershock/outputs/aftershock.blend"))
for root in [obj for obj in bpy.data.objects if obj.name.startswith("Drive.")]:
    meshes = [obj for obj in root.children_recursive if obj.type == "MESH"]
    wheels = [obj.name for obj in root.children_recursive if obj.get("vehicle_wheel") or obj.get("wheel_radius")]
    print(root.name, "meshes", len(meshes), "verts", sum(len(obj.data.vertices) for obj in meshes), "wheels", wheels)
    for obj in sorted(meshes, key=lambda item: len(item.data.vertices), reverse=True)[:12]:
        roles = [slot.material.get("vehicle_role", "") for slot in obj.material_slots if slot.material]
        print(" ", obj.name, len(obj.data.vertices), roles, "keys", bool(obj.data.shape_keys))

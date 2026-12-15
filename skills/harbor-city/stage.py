"""Rebuild/edit the single set and named cameras. No reference film inputs."""

import argparse
import hashlib
import json
import math
import time
from pathlib import Path

import architecture
import bpy
import photography as photo
import street
import traffic
import vehicles

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "research"
CITY = BASE / "2026-12-14-harbor-city"
STILL = BASE / "2026-12-14-harbor-views"
MOVE = BASE / "2026-12-14-harbor-motion"
TRANSFER = BASE / "2026-12-14-harbor-transfer"


def pathof(stage):
    return {"city": CITY, "views": STILL, "motion": MOVE, "transfer": TRANSFER}[stage]


def writej(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tag(s, **data):
    for k, v in data.items():
        s[k] = v


def traffic_for(s, t):
    return traffic.scene(
        max(0, min(6, t)),
        count=s["traffic_count"],
        delay=s["bus_delay"],
        seed=s["traffic_seed"],
    )


def lamps(root, v, rows):
    s = bpy.context.scene
    for k in ("taillight", "indicator"):
        m = bpy.data.materials.get(root.name + "." + k)
        if not m:
            continue
        if k == "taillight" and v["id"] in ("red", "silver"):
            sn = m.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"]
            for index, frame in enumerate(rows):
                sn.default_value = 30 if frame["brake"] else 1.35
                if (
                    index == 0
                    or frame["brake"] != rows[index - 1]["brake"]
                    or index == len(rows) - 1
                ):
                    if index > 0:
                        sn.default_value = 30 if rows[index - 1]["brake"] else 1.35
                        sn.keyframe_insert("default_value", frame=index)
                    sn.default_value = 30 if frame["brake"] else 1.35
                    sn.keyframe_insert("default_value", frame=index + 1)
    if v["id"] in ("red", "silver"):
        # A small red spill lights the wet asphalt during braking.
        light = street.point(
            "Stop reflection " + v["id"], (0, -2.45, 0.58), 0, (1, 0.006, 0.002), 0.38
        )
        light.parent = root
        light.visible_glossy = False
        for index, frame in enumerate(rows):
            if index == 0 or frame["brake"] != rows[index - 1]["brake"]:
                if index:
                    light.data.keyframe_insert("energy", frame=index)
                light.data.energy = 18 if frame["brake"] else 0.3
                light.data.keyframe_insert("energy", frame=index + 1)
    if v["id"] == "bus":
        amber = street.mat("Turn • amber", "FF9F11", 0.22, 0.09, 1)
        mesh = street.Batch()
        mesh.box((-0.92, -5.32, 1.42), (0.234, 0.035, 0.092), amber)
        flash = mesh.finish("07 • Merge indicator")
        flash.parent = root
        sn = amber.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"]
        for n in range(0, 144, 7):
            sn.default_value = (
                18
                if (1 + s["bus_delay"] * 24) <= n < (62 + s["bus_delay"] * 24)
                and n % 14 == 0
                else 0.05
            )
            sn.keyframe_insert("default_value", frame=n + 1)
        f = street.letters(
            "07   WEST PIER" if s["variant"] == "harbor" else "12   MARKT",
            (0, -5.295, 2.12),
            0.178,
            street.mat("LED • Route", "FFD883", 0.28, 0, 2.2),
            (math.pi / 2, 0, 0),
        )
        f.parent = root


def add_traffic(s):
    frames = [traffic_for(s, i / 24) for i in range(144)]
    for j, v in enumerate(frames[0]):
        k = v["kind"]
        if v["id"] == "red" and s["hero"] == "swap":
            k = "sedan"
        if v["id"] == "red" and s["hero"] == "code":
            car = vehicles._build_car("sport", v["color"], "Drive." + v["id"], True)
        else:
            car = vehicles.make(k, v["color"], "Drive." + v["id"], j < 4)
        tag(car, actor=v["id"], palette=v["color"], nominal_type=k)
        for obj in car.children_recursive:
            obj.pass_index = j + 1
        path = [sample[j] for sample in frames]
        samples = [
            (i + 1, (p["x"], p["y"], p["z"]), p["yaw"])
            for i, p in enumerate(path)
            if j < 4 or (i % 6 == 0 or i == 143)
        ]
        vehicles.keyframe_path(car, samples, interpolation="LINEAR")
        if j < 4:
            lamps(car, v, path)
    if s["variant"] == "market":
        return frames
    unlit = street.mat("Inactive lenses", "242423", 0.19, 0.3)
    for i, y in enumerate([-102, -82, -65, -51, -19, -12, 6, 12, 24, 32, 68, 80, 106]):
        car = vehicles.make(
            ("sedan", "suv", "sport")[i % 3],
            ("1E3139", "797E86", "DAAC59", "4B5957", "265466", "67423F")[i % 6],
            "Park.%02d" % i,
            False,
        )
        for obj in car.children_recursive:
            for slot in obj.material_slots:
                if slot.material and slot.material.get("vehicle_role") in (
                    "headlight",
                    "taillight",
                    "indicator",
                ):
                    slot.link = "OBJECT"
                    slot.material = unlit
        car.location = (-8.9 + 0.09 * math.sin(i), y, 0)
        car.rotation_euler[2] = math.pi + 0.016 * math.sin(i)
    return frames


def angle(s, style, t):
    red, black, slv, bus = traffic_for(s, t)[:4]
    if style == "follow" and s["bus_delay"]:
        # Freeze the editorial camera even during timing changes.
        red, black, slv, bus = traffic.scene(
            t, count=4, delay=0, seed=s["traffic_seed"]
        )
    r, v = red["y"], slv["y"]
    if style == "skyline":
        return ((-35, -91, 57), (9, 54, 3), 39, 0, 0)
    if style == "street":
        return ((-7.4, r + 20, 2.25), (3, r - 5, 3.4), 35, 0, 0)
    if style == "low":
        return ((8.35, r + 6.45, 0.68), (4.65, r + 0.19, 0.96), 36, 6.8, 5.6)
    if style == "detail":
        return ((8.32, r + 4.43, 0.81), (5.47, r + 0.72, 0.65), 47, 4.3, 6.3)
    if style == "rain":
        return ((8.78, r - 8.4, 1.31), (4.82, r + 2.5, 1.52), 38, 10, 5.0)
    if style == "night":
        return ((9, r + 11.2, 1.32), (2.27, r - 4, 1.92), 40, 12, 5.0)
    if style == "reverse":
        return ((-7.2, r - 9, 3.15), (5.4, r + 4, 1.4), 35, 0, 0)
    if style == "wide":
        return ((-9, r - 26, 16), (4, r + 12, 1.8), 29, 0, 0)
    if style == "count":
        return ((-75, -46, 208), (2, 14, 0), 20, 0, 0)
    if style == "follow":
        # Do not oscillate with changes in relative speed. Frame both leads and bus.
        return (
            (-5.2 + 0.25 * t, v - 22.9, 13.6 + 0.2 * t),
            (4.58, r + 0.6, 0.7),
            32,
            0,
            0,
        )
    if style == "pursuit":
        return (
            (8.62 + 0.32 * math.sin(t), r + 8.8, 0.93),
            (4.3, r - 0.5, 1.06),
            34,
            10,
            6.3,
        )
    if style == "impact":
        a = traffic.crash(t)["vehicle"]
        yy = a["y"]
        return ((9.42, yy + 9.8, 0.95 + 1.04 * t), (a["x"], yy, 1.0), 36, 0, 0)
    if style == "impact-high":
        a = traffic.crash(t)["vehicle"]
        yy = a["y"]
        return (
            (-7.8 + 0.7 * t, yy - 17 - 1.4 * t, 6 + t * 2.1),
            (a["x"], yy - 5, 0.4),
            35,
            0,
            0,
        )
    if style == "impact-side":
        a = traffic.crash(t)["vehicle"]
        yy = a["y"]
        return ((-8.6, yy - 4.8, 1.5), (a["x"], yy, 1.05), 38, 0, 0)
    raise KeyError(style)


def set_cam(s, style, t):
    return photo.camera(style, *angle(s, style, t))


def motion_camera(s, style):
    for i in range(144):
        cam = set_cam(s, style, i / 24)
        cam.keyframe_insert("location", frame=i + 1)
        cam.keyframe_insert("rotation_euler", frame=i + 1)
    return cam


def build(args):
    start = time.monotonic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = photo.prepare(1280, 12, args.device)
    s.name = "Port Meridian • Rush Hour"
    tag(
        s,
        traffic_count=args.count,
        traffic_seed=args.seed,
        bus_delay=args.delay,
        variant=args.variant,
        hero=args.hero,
        setup=args.setup,
    )
    photo.light_rig()
    arch = architecture.build(args.seed, args.variant)
    street.build(args.seed, args.variant)
    if args.variant == "market":
        import market

        market.boulevard()
    if not args.minimal:
        import extras
        import geography

        geo = geography.build(args.seed, args.variant)
        extras.build(args.seed, args.variant)
        tag(s, geo_buildings=geo["building_count"], geo_roads=geo["road_segment_count"])
    print("SET", time.monotonic() - start, arch["stats"], flush=True)
    if args.setup == "main":
        records = add_traffic(s)
        writej(args.log.parent / (args.log.stem + "-frames.json"), records)
        for view in (
            "skyline",
            "street",
            "low",
            "detail",
            "rain",
            "night",
            "reverse",
            "wide",
            "count",
        ):
            set_cam(s, view, 48 / 24)
        motion_camera(s, "pursuit")
        motion_camera(s, "follow")
    else:
        import incident

        event = incident.build()
        tag(
            s,
            impact_count=len(event["debris"]),
            min_clearance=event["minimum_mesh_clearance_m"],
        )
        motion_camera(s, "impact-high")
        motion_camera(s, "impact-side")
        motion_camera(s, "impact")
    s.frame_set(49)
    photo.weather("wet")
    s.render.filepath = "//frames/port-"
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = 0.36
    bpy.context.view_layer.update()
    for d in bpy.data.screens:
        for area in d.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.clip_end = 1800
                area.spaces.active.overlay.show_overlays = False
                area.spaces.active.shading.color_type = "MATERIAL"
    stats = {
        "settings": vars(args).copy(),
        "version": bpy.app.version_string,
        "architectural": arch["stats"],
        "materials": len(bpy.data.materials),
        "meshes": len(bpy.data.meshes),
        "objects": len(s.objects),
        "unique_polygons": sum(len(me.polygons) for me in bpy.data.meshes),
        "cameras": [c.name for c in bpy.data.cameras],
        "stats": s.statistics(bpy.context.view_layer),
    }
    for k, x in stats["settings"].items():
        if isinstance(x, Path):
            stats["settings"][k] = str(x)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out), compress=True)
    stats.update(
        seconds=time.monotonic() - start,
        sha256=sha(args.out),
        size=args.out.stat().st_size,
    )
    writej(args.log, stats)
    print(stats, flush=True)


if __name__ == "__main__":
    pa = argparse.ArgumentParser()
    pa.add_argument("out", type=Path)
    pa.add_argument("log", type=Path)
    pa.add_argument("--seed", type=int, default=137)
    pa.add_argument("--variant", choices=["harbor", "market"], default="harbor")
    pa.add_argument("--hero", choices=["asset", "code", "swap"], default="asset")
    pa.add_argument("--count", type=int, default=20)
    pa.add_argument("--device", default="GPU")
    pa.add_argument("--setup", choices=["main", "incident"], default="main")
    pa.add_argument("--delay", type=float, default=0.0)
    pa.add_argument("--minimal", action="store_true")
    args = pa.parse_args()
    args.out = args.out.resolve()
    build(args)

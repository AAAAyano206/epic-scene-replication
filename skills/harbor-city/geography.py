"""Build the real-data outskirts used by the harbour-city experiments.

The centre of the scene is deliberately left empty for the authored hero street.
Only OpenStreetMap building footprints and road centrelines outside that clear area
are converted.  The cached extracts are produced by ``geography-fetch.py``.
"""

from __future__ import annotations

import json
import math
import random
import re
from pathlib import Path
from typing import Iterable

import bpy

REPO_ROOT = Path(__file__).resolve().parents[2]
CACHE_ROOT = REPO_ROOT / ".runtime" / "harbor-map"
CLEAR_X = 85.0
CLEAR_Y_MIN = -180.0
CLEAR_Y_MAX = 215.0
MAX_RADIUS = 650.0

SOURCES = {
    "harbor": {
        "path": CACHE_ROOT / "harbor-osm.json",
        "label": "Leith, Edinburgh, Scotland",
        "center": (55.9765, -3.1690),
        "rotation": math.radians(-10.0),
        "source": "https://www.openstreetmap.org/#map=16/55.9765/-3.1690",
    },
    "market": {
        "path": CACHE_ROOT / "market-osm.json",
        "label": "Delfshaven, Rotterdam, Netherlands",
        "center": (51.9083, 4.4420),
        "rotation": math.radians(8.0),
        "source": "https://www.openstreetmap.org/#map=16/51.9083/4.4420",
    },
}


def _material(
    name: str, color: tuple[float, float, float, float], *, roughness=0.75, brick=False
):
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Specular IOR Level"].default_value = 0.28
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    if brick:
        texture = nodes.new("ShaderNodeTexBrick")
        texture.inputs["Color1"].default_value = tuple(c * 0.72 for c in color[:3]) + (
            1.0,
        )
        texture.inputs["Color2"].default_value = tuple(
            min(1.0, c * 1.14) for c in color[:3]
        ) + (1.0,)
        texture.inputs["Mortar"].default_value = (0.16, 0.14, 0.12, 1.0)
        texture.inputs["Scale"].default_value = 5.0
        texture.inputs["Mortar Size"].default_value = 0.018
        mapping = nodes.new("ShaderNodeMapping")
        texcoord = nodes.new("ShaderNodeTexCoord")
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.14
        bump.inputs["Distance"].default_value = 0.08
        # Object coordinates stay in scene metres even though each material batch
        # covers hundreds of metres.  Generated coordinates would stretch a few
        # bricks across the entire merged outskirts mesh.
        links.new(texcoord.outputs["Object"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], texture.inputs["Vector"])
        links.new(texture.outputs["Color"], shader.inputs["Base Color"])
        links.new(texture.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def _road_material(name: str):
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    material = bpy.data.materials.new(name)
    material.diffuse_color = (0.055, 0.062, 0.068, 1.0)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (0.032, 0.038, 0.044, 1.0)
    shader.inputs["Roughness"].default_value = 0.28
    shader.inputs["Specular IOR Level"].default_value = 0.38
    return material


def _window_material(name: str, warm: bool = False):
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    material = bpy.data.materials.new(name)
    material.diffuse_color = (
        (0.31, 0.20, 0.085, 1.0) if warm else (0.018, 0.030, 0.042, 1.0)
    )
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = material.diffuse_color
    shader.inputs["Roughness"].default_value = 0.17 if warm else 0.10
    shader.inputs["Metallic"].default_value = 0.12
    if warm and shader.inputs.get("Emission Color") is not None:
        shader.inputs["Emission Color"].default_value = (0.95, 0.47, 0.10, 1.0)
        shader.inputs["Emission Strength"].default_value = 1.35
    return material


def _collection(name: str):
    old = bpy.data.collections.get(name)
    if old is not None:
        for obj in list(old.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(old)
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


def _number(value, default=None):
    if value is None:
        return default
    match = re.search(r"[-+]?\d+(?:\.\d+)?", str(value).replace(",", "."))
    return float(match.group()) if match else default


def _height(tags: dict, feature_id: int, variant: str) -> tuple[float, float]:
    height = _number(tags.get("height"))
    if height is None:
        levels = _number(tags.get("building:levels"))
        if levels is not None:
            height = max(2.8, levels * 3.15)
    if height is None:
        rng = random.Random(
            (feature_id << 2) ^ (0x51F if variant == "harbor" else 0xA73)
        )
        use = tags.get("building", "yes")
        if use in {"industrial", "warehouse", "retail", "supermarket"}:
            height = rng.uniform(5.5, 10.0)
        elif use in {"church", "cathedral"}:
            height = rng.uniform(18.0, 31.0)
        else:
            height = (
                rng.uniform(9.5, 22.0)
                if variant == "harbor"
                else rng.uniform(8.0, 18.0)
            )
    minimum = _number(tags.get("min_height"), 0.0) or 0.0
    return max(minimum + 2.5, min(height, 55.0)), max(0.0, min(minimum, height - 2.5))


def _project(lat: float, lon: float, variant: str) -> tuple[float, float]:
    source = SOURCES[variant]
    lat0, lon0 = source["center"]
    east = (lon - lon0) * 111_320.0 * math.cos(math.radians(lat0))
    north = (lat - lat0) * 110_540.0
    angle = source["rotation"]
    x = math.cos(angle) * east - math.sin(angle) * north
    y = math.sin(angle) * east + math.cos(angle) * north
    return x, y


def _geometry(element: dict, variant: str) -> list[tuple[float, float]]:
    points = []
    for point in element.get("geometry", []):
        if "lat" in point and "lon" in point:
            xy = _project(point["lat"], point["lon"], variant)
            if not points or math.dist(points[-1], xy) > 0.02:
                points.append(xy)
    if len(points) > 1 and math.dist(points[0], points[-1]) < 0.1:
        points.pop()
    return points


def _bounds(points: Iterable[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def _overlaps_clear(points: list[tuple[float, float]]) -> bool:
    xmin, ymin, xmax, ymax = _bounds(points)
    return (
        xmin < CLEAR_X and xmax > -CLEAR_X and ymin < CLEAR_Y_MAX and ymax > CLEAR_Y_MIN
    )


def _signed_area(points: list[tuple[float, float]]) -> float:
    return 0.5 * sum(
        x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1])
    )


def _segment_crosses_clear(a: tuple[float, float], b: tuple[float, float]) -> bool:
    """Return true when a segment enters the reserved hero-street rectangle."""
    x0, y0 = a
    x1, y1 = b
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in (
        (-dx, x0 + CLEAR_X),
        (dx, CLEAR_X - x0),
        (-dy, y0 - CLEAR_Y_MIN),
        (dy, CLEAR_Y_MAX - y0),
    ):
        if abs(p) < 1e-9:
            if q < 0:
                return False
            continue
        r = q / p
        if p < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return False
    return True


def _point_in_clear(point: tuple[float, float]) -> bool:
    return abs(point[0]) < CLEAR_X and CLEAR_Y_MIN < point[1] < CLEAR_Y_MAX


def _road_width(tags: dict) -> float:
    explicit = _number(tags.get("width"))
    if explicit is not None:
        return max(1.2, min(explicit, 18.0))
    highway = tags.get("highway", "service")
    base = {
        "motorway": 14.0,
        "trunk": 12.0,
        "primary": 10.0,
        "secondary": 8.5,
        "tertiary": 7.0,
        "residential": 5.5,
        "living_street": 4.0,
        "service": 3.6,
        "cycleway": 2.1,
        "footway": 1.7,
        "path": 1.4,
    }.get(highway, 3.0)
    lanes = _number(tags.get("lanes"))
    return max(base, lanes * 3.1 if lanes else base)


def _mesh_object(
    name: str, vertices, faces, materials, collection, face_materials=None
):
    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    for material in materials:
        mesh.materials.append(material)
    if face_materials is not None:
        for polygon, index in zip(mesh.polygons, face_materials):
            polygon.material_index = index
    return obj


def _buildings(elements: list[dict], variant: str, seed: int, collection):
    palettes = (
        ((0.30, 0.18, 0.12, 1.0), (0.12, 0.105, 0.095, 1.0)),
        ((0.44, 0.31, 0.23, 1.0), (0.14, 0.13, 0.12, 1.0)),
        ((0.36, 0.34, 0.30, 1.0), (0.10, 0.105, 0.11, 1.0)),
        ((0.50, 0.44, 0.35, 1.0), (0.16, 0.15, 0.14, 1.0)),
    )
    materials = []
    for index, (facade, roof) in enumerate(palettes):
        materials.append(
            (
                _material(f"geo-{variant}-facade-{index}", facade, brick=True),
                _material(f"geo-{variant}-roof-{index}", roof, roughness=0.82),
            )
        )
    batches = [{"vertices": [], "faces": [], "material": []} for _ in palettes]
    windows = {"vertices": [], "faces": [], "material": []}
    accepted = 0
    skipped_clear = 0
    for element in elements:
        tags = element.get("tags", {})
        if "building" not in tags:
            continue
        points = _geometry(element, variant)
        if len(points) < 3 or max(math.hypot(x, y) for x, y in points) > MAX_RADIUS:
            continue
        area = abs(_signed_area(points))
        if area < 7.0 or area > 40_000.0:
            continue
        if _overlaps_clear(points):
            skipped_clear += 1
            continue
        if _signed_area(points) < 0:
            points.reverse()
        height, minimum = _height(tags, int(element["id"]), variant)
        style = random.Random(seed ^ int(element["id"])).randrange(len(palettes))
        batch = batches[style]
        offset = len(batch["vertices"])
        count = len(points)
        batch["vertices"].extend((x, y, minimum) for x, y in points)
        batch["vertices"].extend((x, y, height) for x, y in points)
        for index in range(count):
            nxt = (index + 1) % count
            batch["faces"].append(
                (
                    offset + index,
                    offset + nxt,
                    offset + count + nxt,
                    offset + count + index,
                )
            )
            batch["material"].append(0)
        batch["faces"].append(tuple(offset + count + index for index in range(count)))
        batch["material"].append(1)
        # Add instancing-friendly facade cards only to walls facing the hero area.
        # They provide distant scale cues without fabricating survey geometry.
        for edge_index, (a, b) in enumerate(zip(points, points[1:] + points[:1])):
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            if length < 3.2:
                continue
            tx, ty = dx / length, dy / length
            outward = (ty, -tx)
            midpoint = ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5)
            to_centre = (-midpoint[0], -midpoint[1])
            if outward[0] * to_centre[0] + outward[1] * to_centre[1] <= 0:
                continue
            columns = min(14, max(1, int(length / 3.1)))
            floors = min(10, max(1, int((height - minimum - 2.1) / 3.15)))
            pitch = length / columns
            window_width = min(1.35, pitch * 0.46)
            for floor in range(floors):
                z0 = minimum + 1.25 + floor * 3.15
                z1 = min(height - 0.65, z0 + 1.42)
                if z1 <= z0:
                    continue
                for column in range(columns):
                    along = (column + 0.5) * pitch
                    cx = a[0] + tx * along + outward[0] * 0.045
                    cy = a[1] + ty * along + outward[1] * 0.045
                    hx, hy = tx * window_width * 0.5, ty * window_width * 0.5
                    window_offset = len(windows["vertices"])
                    windows["vertices"].extend(
                        (
                            (cx - hx, cy - hy, z0),
                            (cx + hx, cy + hy, z0),
                            (cx + hx, cy + hy, z1),
                            (cx - hx, cy - hy, z1),
                        )
                    )
                    windows["faces"].append(
                        (
                            window_offset,
                            window_offset + 1,
                            window_offset + 2,
                            window_offset + 3,
                        )
                    )
                    lit = random.Random(
                        seed
                        ^ int(element["id"])
                        ^ (edge_index << 11)
                        ^ (floor << 5)
                        ^ column
                    )
                    windows["material"].append(1 if lit.random() < 0.075 else 0)
        accepted += 1
    objects = []
    for index, batch in enumerate(batches):
        if batch["faces"]:
            objects.append(
                _mesh_object(
                    f"GEO {variant} buildings {index + 1}",
                    batch["vertices"],
                    batch["faces"],
                    materials[index],
                    collection,
                    batch["material"],
                )
            )
    if windows["faces"]:
        objects.append(
            _mesh_object(
                f"GEO {variant} facade windows",
                windows["vertices"],
                windows["faces"],
                (
                    _window_material(f"geo-{variant}-window-dark"),
                    _window_material(f"geo-{variant}-window-warm", warm=True),
                ),
                collection,
                windows["material"],
            )
        )
    return objects, accepted, skipped_clear, len(windows["faces"])


def _roads(elements: list[dict], variant: str, collection):
    vertices, faces = [], []
    accepted = 0
    for element in elements:
        tags = element.get("tags", {})
        if "highway" not in tags:
            continue
        points = _geometry(element, variant)
        width = _road_width(tags)
        for a, b in zip(points, points[1:]):
            if max(
                math.hypot(*a), math.hypot(*b)
            ) > MAX_RADIUS or _segment_crosses_clear(a, b):
                continue
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            if length < 0.4:
                continue
            nx, ny = -dy / length * width * 0.5, dx / length * width * 0.5
            corners = (
                (a[0] + nx, a[1] + ny),
                (b[0] + nx, b[1] + ny),
                (b[0] - nx, b[1] - ny),
                (a[0] - nx, a[1] - ny),
            )
            if any(_point_in_clear(point) for point in corners):
                continue
            offset = len(vertices)
            vertices.extend((x, y, 0.035) for x, y in corners)
            faces.append((offset, offset + 1, offset + 2, offset + 3))
            accepted += 1
    objects = []
    if faces:
        objects.append(
            _mesh_object(
                f"GEO {variant} roads",
                vertices,
                faces,
                [_road_material(f"geo-{variant}-wet-road")],
                collection,
            )
        )
    return objects, accepted


def build(seed: int = 137, variant: str = "harbor"):
    """Create the real-data outskirts and return objects plus source metadata.

    ``variant`` is ``harbor`` for Leith or ``market`` for Delfshaven.  The
    reserved rectangle ``abs(x) < 85`` and ``-180 < y < 215`` stays empty.
    """
    if variant not in SOURCES:
        raise ValueError(f"variant must be one of {sorted(SOURCES)}, got {variant!r}")
    source = SOURCES[variant]
    if not source["path"].is_file():
        raise FileNotFoundError(
            f"Missing {source['path']}. Run skills/harbor-city/geography-fetch.py {variant}."
        )
    data = json.loads(source["path"].read_text())
    elements = data.get("elements")
    if not isinstance(elements, list):
        raise ValueError(f"Invalid OpenStreetMap extract: {source['path']}")
    collection = _collection(f"GEO OSM {variant}")
    collection["attribution"] = "© OpenStreetMap contributors"
    collection["license"] = "ODbL 1.0 — https://www.openstreetmap.org/copyright"
    collection["source"] = source["source"]
    collection["source_label"] = source["label"]
    collection["source_timestamp"] = data.get("osm3s", {}).get(
        "timestamp_osm_base", "unknown"
    )
    collection["clear_area"] = f"abs(x)<{CLEAR_X}; {CLEAR_Y_MIN}<y<{CLEAR_Y_MAX}"
    buildings, building_count, skipped_clear, window_count = _buildings(
        elements, variant, seed, collection
    )
    roads, road_segment_count = _roads(elements, variant, collection)
    return {
        "collection": collection,
        "objects": buildings + roads,
        "variant": variant,
        "source": source["source"],
        "source_timestamp": collection["source_timestamp"],
        "building_count": building_count,
        "window_count": window_count,
        "road_segment_count": road_segment_count,
        "skipped_clear_buildings": skipped_clear,
    }


__all__ = ["build", "SOURCES", "CLEAR_X", "CLEAR_Y_MIN", "CLEAR_Y_MAX", "MAX_RADIUS"]

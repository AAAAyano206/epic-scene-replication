"""Deterministic rain-city set for the Twinspan continuous chase.

The avenue runs along +Y, X points right, Z points up, and the driveable
surface is Z=0.  ``build()`` creates static geometry only.
"""

from __future__ import annotations

import math
import os
import random
from pathlib import Path

import bpy


COLLECTION_NAME = "CITY_STATIC"
ROAD_MIN_Y = -130.0
ROAD_MAX_Y = 1830.0
CURB_X = 16.0
INTERSECTIONS = (115.0, 420.0, 745.0, 1070.0, 1395.0, 1700.0)
ASSET_DIR = Path(__file__).with_name("assets")


def _material(name, base, metallic=0.0, roughness=0.45, emission=None):
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.diffuse_color = (*base, 1.0)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.24
        bsdf.inputs["Coat Roughness"].default_value = 0.12
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission[:3], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission[3]
    return material


def _wet_asphalt():
    material = bpy.data.materials.get("TS wet photographed asphalt") or bpy.data.materials.new(
        "TS wet photographed asphalt"
    )
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    texcoord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (0.105, 0.105, 0.105)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.2
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.72
    fine = nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 82.0
    fine.inputs["Detail"].default_value = 3.0
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.014, 0.019, 0.021, 1)
    ramp.color_ramp.elements[1].color = (0.075, 0.082, 0.085, 1)
    rough = nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.065
    rough.inputs["To Max"].default_value = 0.24
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.018
    # Object coordinates preserve metre-scale tiling across the 1.96 km road.
    links.new(texcoord.outputs["Object"], mapping.inputs["Vector"])
    if all((ASSET_DIR / filename).exists() for filename in (
        "asphalt_01_diff_2k.jpg", "asphalt_01_nor_gl_2k.jpg", "asphalt_01_rough_2k.jpg"
    )):
        diffuse = nodes.new("ShaderNodeTexImage")
        diffuse.image = bpy.data.images.load(str(ASSET_DIR / "asphalt_01_diff_2k.jpg"), check_existing=True)
        diffuse.projection = "BOX"
        diffuse.projection_blend = .18
        normal_tex = nodes.new("ShaderNodeTexImage")
        normal_tex.image = bpy.data.images.load(str(ASSET_DIR / "asphalt_01_nor_gl_2k.jpg"), check_existing=True)
        normal_tex.image.colorspace_settings.name = "Non-Color"
        normal_tex.projection = "BOX"
        normal = nodes.new("ShaderNodeNormalMap")
        normal.inputs["Strength"].default_value = .58
        rough_tex = nodes.new("ShaderNodeTexImage")
        rough_tex.image = bpy.data.images.load(str(ASSET_DIR / "asphalt_01_rough_2k.jpg"), check_existing=True)
        rough_tex.image.colorspace_settings.name = "Non-Color"
        rough_tex.projection = "BOX"
        wet_range = nodes.new("ShaderNodeMapRange")
        wet_range.inputs["To Min"].default_value = .15
        wet_range.inputs["To Max"].default_value = .38
        for texture in (diffuse, normal_tex, rough_tex):
            links.new(mapping.outputs["Vector"], texture.inputs["Vector"])
        links.new(diffuse.outputs["Color"], bsdf.inputs["Base Color"])
        links.new(normal_tex.outputs["Color"], normal.inputs["Color"])
        links.new(normal.outputs["Normal"], bsdf.inputs["Normal"])
        links.new(rough_tex.outputs["Color"], wet_range.inputs["Value"])
        links.new(wet_range.outputs["Result"], bsdf.inputs["Roughness"])
    else:
        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        links.new(noise.outputs["Fac"], rough.inputs["Value"])
        links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
        links.new(fine.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Metallic"].default_value = .04
    bsdf.inputs["IOR"].default_value = 1.46
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = .28
        bsdf.inputs["Coat Roughness"].default_value = .13
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return material


def _glass(name="TS architectural glass", tint=(.045, .085, .11)):
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*tint, 1)
    bsdf.inputs["Metallic"].default_value = .52
    bsdf.inputs["Roughness"].default_value = .11
    bsdf.inputs["IOR"].default_value = 1.48
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = .7
        bsdf.inputs["Coat Roughness"].default_value = .055
    return material


def _pbr_facade(name, asset, fallback, scale=.2):
    """Build a boxed PBR facade material, with a plain-color safe fallback."""
    filenames = {key: ASSET_DIR / f"{asset}_{key}_2k.jpg" for key in ("diff", "nor_gl", "rough")}
    if not all(path.exists() for path in filenames.values()):
        return _material(name, fallback, 0, .52)
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    texcoord, mapping = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (scale, scale, scale)
    links.new(texcoord.outputs["Object"], mapping.inputs["Vector"])
    textures = {}
    for key, path in filenames.items():
        texture = nodes.new("ShaderNodeTexImage")
        texture.image = bpy.data.images.load(str(path), check_existing=True)
        texture.projection = "BOX"
        texture.projection_blend = .12
        if key != "diff":
            texture.image.colorspace_settings.name = "Non-Color"
        links.new(mapping.outputs["Vector"], texture.inputs["Vector"])
        textures[key] = texture
    normal = nodes.new("ShaderNodeNormalMap")
    normal.inputs["Strength"].default_value = .34
    rough_range = nodes.new("ShaderNodeMapRange")
    rough_range.inputs["To Min"].default_value = .30
    rough_range.inputs["To Max"].default_value = .62
    links.new(textures["diff"].outputs["Color"], bsdf.inputs["Base Color"])
    links.new(textures["nor_gl"].outputs["Color"], normal.inputs["Color"])
    links.new(normal.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(textures["rough"].outputs["Color"], rough_range.inputs["Value"])
    links.new(rough_range.outputs["Result"], bsdf.inputs["Roughness"])
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return material


def _cube(name, location, scale, material, collection, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    collection.objects.link(obj)
    bpy.context.collection.objects.unlink(obj)
    if bevel:
        modifier = obj.modifiers.new("edge catches", "BEVEL")
        modifier.width = bevel
        modifier.segments = 2
    return obj


def _mesh_object(name, verts, faces, material, collection, materials=None, material_ids=None):
    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    if materials:
        for item in materials:
            mesh.materials.append(item)
        if material_ids:
            for polygon, index in zip(mesh.polygons, material_ids):
                polygon.material_index = index
    else:
        mesh.materials.append(material)
    return obj


def _quad(accum, a, b, c, d):
    offset = len(accum[0])
    accum[0].extend((a, b, c, d))
    accum[1].append((offset, offset + 1, offset + 2, offset + 3))


def _box_faces(accum, center, size):
    cx, cy, cz = center
    sx, sy, sz = size
    x0, x1 = cx - sx / 2, cx + sx / 2
    y0, y1 = cy - sy / 2, cy + sy / 2
    z0, z1 = cz - sz / 2, cz + sz / 2
    for face in (
        ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)),
        ((x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (x1, y0, z1)),
        ((x0, y0, z0), (x0, y0, z1), (x1, y0, z1), (x1, y0, z0)),
        ((x1, y1, z0), (x1, y1, z1), (x0, y1, z1), (x0, y1, z0)),
        ((x0, y1, z0), (x0, y1, z1), (x0, y0, z1), (x0, y0, z0)),
        ((x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)),
    ):
        _quad(accum, *face)


def _road(collection, mats):
    length = ROAD_MAX_Y - ROAD_MIN_Y
    _cube("avenue wet carriageway", (0, 850, -.10), (CURB_X, length / 2, .1), mats["asphalt"], collection)
    segments = (ROAD_MIN_Y,) + INTERSECTIONS + (ROAD_MAX_Y,)
    for a, b in zip(segments[:-1], segments[1:]):
        a += 10.5
        b -= 10.5
        for side in (-1, 1):
            _cube("granite sidewalk", (side * 20.7, (a+b)*.5, .1), (4.7, (b-a)*.5, .1), mats["sidewalk"], collection)
            _cube("stone curb", (side * 16.18, (a+b)*.5, .14), (.18, (b-a)*.5, .14), mats["curb"], collection, .03)
    for idx, y in enumerate(INTERSECTIONS):
        _cube(f"cross street {idx + 1}", (0, y, -.074), (105, 10.5, .07), mats["asphalt"], collection)
    markings = ([], [])
    for x in (-.18, .18):
        _quad(markings, (x - .055, ROAD_MIN_Y, .012), (x + .055, ROAD_MIN_Y, .012),
              (x + .055, ROAD_MAX_Y, .012), (x - .055, ROAD_MAX_Y, .012))
    for x in (-12., -8., -4., 4., 8., 12.):
        for y in range(-125, 1830, 12):
            if not any(abs(y - cross) < 15 for cross in INTERSECTIONS):
                _quad(markings, (x - .045, y, .013), (x + .045, y, .013),
                      (x + .045, y + 5.3, .013), (x - .045, y + 5.3, .013))
    marker = _mesh_object("lane markings", *markings, mats["white"], collection,
                          materials=[mats["yellow"], mats["white"]])
    for index, polygon in enumerate(marker.data.polygons):
        polygon.material_index = 0 if index < 2 else 1
    crosswalks = ([], [])
    for y in INTERSECTIONS:
        for direction in (-1, 1):
            base_y = y + direction * 13.5
            for x in range(-14, 15, 2):
                _quad(crosswalks, (x - .68, base_y - 1.5, .016), (x + .68, base_y - 1.5, .016),
                      (x + .68, base_y + 1.5, .016), (x - .68, base_y + 1.5, .016))
    _mesh_object("worn crosswalks", *crosswalks, mats["white"], collection)
    repairs, seams, manholes = ([], []), ([], []), ([], [])
    for index, y0 in enumerate(range(-105, 1820, 73)):
        x = (-10, -6, -2, 2, 6, 10)[index % 6]
        width = 1.1 + (index % 4) * .37
        length_patch = 7.5 + (index * 7) % 19
        _quad(repairs, (x - width, y0, .006), (x + width, y0 + .28, .006),
              (x + width * .76, y0 + length_patch, .006), (x - width * .83, y0 + length_patch - .18, .006))
        # Narrow tar snakes are deliberately irregular and never collide physically.
        for step in range(3):
            sy = y0 + 3 + step * 4.7
            sx = x + math.sin(index * 1.7 + step) * 1.8
            _quad(seams, (sx - .032, sy, .009), (sx + .032, sy, .009),
                  (sx + .29, sy + 3.4, .009), (sx + .22, sy + 3.4, .009))
    for index, y in enumerate(range(-60, 1810, 94)):
        cx = (-11.7, -6.2, 6.4, 11.4)[index % 4]
        radius, start = .42, len(manholes[0])
        manholes[0].append((cx, y, .019))
        for vertex in range(20):
            angle = vertex * 2 * math.pi / 20
            manholes[0].append((cx + radius * math.cos(angle), y + radius * math.sin(angle), .019))
        for vertex in range(20):
            manholes[1].append((start, start + 1 + vertex, start + 1 + (vertex + 1) % 20))
    _mesh_object("asphalt repair islands", *repairs, mats["patch"], collection)
    _mesh_object("sealed pavement cracks", *seams, mats["seam"], collection)
    _mesh_object("cast iron manhole covers", *manholes, mats["manhole"], collection)


def _building_shells(collection, mats, rng):
    shells, windows, mullions, shops, roofs = ([], []), ([], []), ([], []), ([], []), ([], [])
    palette = (mats["limestone"], mats["brick"], mats["concrete"], mats["blueglass"], mats["charcoal"])
    shell_ids, window_ids = [], []
    aerial=os.environ.get("AERIAL")=="1"
    detail_rng=random.Random(481)
    parapets,ducts,solar,plant,tar=[([],[]) for _ in range(5)]
    boundaries = (ROAD_MIN_Y - 15,) + INTERSECTIONS + (ROAD_MAX_Y + 15,)
    blocks = [(begin + 17, end - 17) for begin, end in zip(boundaries[:-1], boundaries[1:])]
    building_index = 0
    for side in (-1, 1):
        for block_index, (begin, end) in enumerate(blocks):
            y = begin
            while y < end - 10:
                width = min(rng.uniform(19, 34), end - y)
                if width < 11:
                    break
                district = block_index % 5
                height = rng.uniform(*((24, 54), (42, 86), (30, 66), (70, 138), (38, 92))[district])
                depth = rng.uniform(18, 31)
                if aerial:height=max(13.,height*.228)
                setback = rng.uniform(0, 3) + (2.5 if height > 100 else 0)
                facade_x = side * (23.2 + setback)
                center_x, center_y = facade_x + side * depth / 2, y + width / 2
                _box_faces(shells, (center_x, center_y, height / 2), (depth, width - .6, height))
                shell_ids.extend([(district if building_index % 3 else (building_index//3 + 1)) % len(palette)] * 6)
                ground = 5.0
                floor_height = 3.1 if district != 3 else 3.45
                floors = max(4, int((height - ground - 1.8) / floor_height))
                bays = max(3, int((width - 2) / (2.4 if district != 3 else 1.9)))
                bay_w = (width - 2.2) / bays
                panel_x = facade_x - side * .055
                for floor in range(floors):
                    z0 = ground + floor * floor_height + .48
                    z1 = min(z0 + floor_height - .88, height - .7)
                    if z1 <= z0:
                        continue
                    for bay in range(bays):
                        y0 = y + 1.2 + bay * bay_w + .18
                        y1 = y + 1.2 + (bay + 1) * bay_w - .18
                        face = ((panel_x, y0, z0), (panel_x, y1, z0), (panel_x, y1, z1), (panel_x, y0, z1))
                        if side > 0:
                            face = tuple(reversed(face))
                        _quad(windows, *face)
                        window_ids.append(1 if ((floor * 11 + bay * 7 + building_index * 3) % 31) in (4,) else 0)
                for bay in range(bays + 1):
                    _box_faces(mullions, (panel_x - side * .045, y + 1.15 + bay * bay_w,
                                           height / 2 + 2.1), (.13, .11, height - 4.2))
                shop_x = facade_x - side * .12
                count = max(2, int(width / 4.5))
                span = (width - 2.2) / count
                for bay in range(count):
                    y0 = y + 1.1 + bay * span + .16
                    y1 = y + 1.1 + (bay + 1) * span - .16
                    face = ((shop_x, y0, .42), (shop_x, y1, .42), (shop_x, y1, 4.05), (shop_x, y0, 4.05))
                    if side > 0:
                        face = tuple(reversed(face))
                    _quad(shops, *face)
                _box_faces(roofs, (center_x, center_y, height + .52), (depth + .25, width - .35, 1.05))
                if building_index % 3:
                    _box_faces(roofs, (center_x - side * rng.uniform(0, depth * .15), center_y, height + 1.55),
                               (rng.uniform(4, 8), rng.uniform(4, 9), 1.7))
                if building_index % 7 == 0 and height > 70:
                    _box_faces(roofs, (center_x, center_y, height + 4.6), (depth * .66, width * .62, 7.3))
                if aerial and 630<y<1310:
                    roof_z=height+1.09
                    cx=center_x;cy=center_y
                    U=detail_rng.uniform
                    for sign in [-1,1]:
                        _box_faces(parapets,(cx+(.5*depth-.09)*sign,cy,roof_z+.22),(.23,width-.51,.54))
                        _box_faces(parapets,(cx,cy+(.5*width-.35)*sign,roof_z+.22),(depth,.26,.56))
                    _box_faces(tar,(cx,cy,roof_z),(depth-.38,width-.79,.076))
                    for i in range(detail_rng.randint(4,11)):
                        px=cx+U(-.398,.398)*depth;py=cy+U(-.407,.407)*width
                        _box_faces(plant,(px,py,roof_z+.43),(U(1.1,2.32),U(1,2),.79))
                        _box_faces(solar,(px,py,roof_z+.844),(.84,.8,.07))
                        _box_faces(ducts,((cx+px)*.5,py,roof_z+.172),(abs(cx-px)+.22,.38,.31))
                    for m in range(3):
                        _box_faces(ducts,(cx+.51*m,cy,roof_z+.232),(.192,width*.785,.26))
                    for m in range(5):
                        for n in range(3):
                            _box_faces(solar,(cx+side*(3.+n*1.64),cy-.38*width+1.104*m,roof_z+.37),(1.55,.997,.14))
                    for j in range(5):
                        _box_faces(parapets,(cx,cy+(j-2)*width/6,roof_z+.05),(depth-.46,.055,.064))
                building_index += 1
                y += width + rng.uniform(1.2, 3.3)
    _mesh_object("architectural building shells", *shells, None, collection,
                 materials=palette, material_ids=shell_ids)
    _mesh_object("office and apartment windows", *windows, None, collection,
                 materials=[mats["window"], mats["windowlit"]], material_ids=window_ids)
    _mesh_object("facade mullions", *mullions, mats["metal"], collection)
    _mesh_object("street shop glazing", *shops, mats["shopglass"], collection)
    _mesh_object("rooftops and mechanical plant", *roofs, mats["roof"], collection)
    if aerial:
        for nm,pieces,clr in [('Plant',plant,(.29,.265,.228)),('Ducts',ducts,(.228,.222,.21)),('Solar',solar,(.019,.041,.067)),('Tar',tar,(.085,.091,.098)),('Parapet',parapets,(.261,.22,.18))]:
            _mesh_object('Roof '+nm,*pieces,_material('Aerial '+nm,clr,.4,.61),collection)


def _distant_skyline(collection, mats, rng):
    geometry = ([], [])
    materials = [mats["blueglass"], mats["concrete"], mats["charcoal"], mats["limestone"]]
    material_ids = []
    for side in (-1, 1):
        for row in range(2):
            for index in range(30):
                y = ROAD_MIN_Y - 80 + index * 68 + rng.uniform(-12, 12)
                width, depth = rng.uniform(28, 58), rng.uniform(26, 52)
                height = rng.uniform(55, 125) * (1.25 if index in (8, 19, 24) else 1)
                _box_faces(geometry, (side * (52 + row * 41 + rng.uniform(-6, 9)), y, height / 2),
                           (depth, width, height))
                material_ids.extend([index % len(materials)] * 6)
    _mesh_object("distant layered skyline", *geometry, None, collection,
                 materials=materials, material_ids=material_ids)


def _corner_shops(collection, mats, rng):
    """Lower, irregular side-street frontage breaks the office-canyon silhouette."""
    shells, glazing, roofs = ([], []), ([], []), ([], [])
    shell_ids = []
    materials = [mats["brick"], mats["concrete"], mats["limestone"], mats["charcoal"]]
    for cross_index, center_y in enumerate(INTERSECTIONS):
        for road_side in (-1, 1):
            facade_y = center_y + road_side * 18.2
            for street_side in (-1, 1):
                for slot, x_abs in enumerate((32, 48, 66, 86)):
                    x = street_side * x_abs
                    width_x = 13.5 + (slot * 3 + cross_index) % 8
                    depth_y = rng.uniform(10.5, 15.5)
                    height = rng.uniform(8.5, 18.5) + (5 if slot == 3 and cross_index % 2 else 0)
                    center = (x, facade_y + road_side * depth_y / 2, height / 2)
                    _box_faces(shells, center, (width_x, depth_y, height))
                    shell_ids.extend([(cross_index + slot) % len(materials)] * 6)
                    # Continuous shop glazing faces the cross street and has deep piers.
                    face_y = facade_y - road_side * .055
                    for bay in range(3):
                        x0 = x - width_x / 2 + .7 + bay * (width_x - 1.4) / 3 + .14
                        x1 = x - width_x / 2 + .7 + (bay + 1) * (width_x - 1.4) / 3 - .14
                        face = ((x0, face_y, .42), (x1, face_y, .42), (x1, face_y, 3.55), (x0, face_y, 3.55))
                        if road_side < 0:
                            face = tuple(reversed(face))
                        _quad(glazing, *face)
                    _box_faces(roofs, (x, facade_y + road_side * depth_y / 2, height + .55),
                               (width_x + .2, depth_y + .2, 1.1))
                    if (slot + cross_index) % 3 == 0:
                        _box_faces(roofs, (x, facade_y - road_side * .72, 4.05),
                                   (width_x * .72, 1.4, .16))
    _mesh_object("side-street corner buildings", *shells, None, collection,
                 materials=materials, material_ids=shell_ids)
    _mesh_object("side-street shop windows", *glazing, mats["shopglass"], collection)
    _mesh_object("corner shop parapets and awnings", *roofs, mats["roof"], collection)


def _street_furniture(collection, mats):
    poles, signals, green, red, bollards, trunks, leaves = [( [], [] ) for _ in range(7)]

    def prism(accum, center, radius, height, sides=8):
        cx, cy, z0 = center
        start = len(accum[0])
        for z in (z0, z0 + height):
            for index in range(sides):
                angle = index * 2 * math.pi / sides
                accum[0].append((cx + radius * math.cos(angle), cy + radius * math.sin(angle), z))
        accum[1].append(tuple(start + index for index in reversed(range(sides))))
        accum[1].append(tuple(start + sides + index for index in range(sides)))
        for index in range(sides):
            next_index = (index + 1) % sides
            accum[1].append((start + index, start + next_index,
                             start + sides + next_index, start + sides + index))

    for y in range(-110, 1820, 31):
        if any(abs(y - cross) < 25 for cross in INTERSECTIONS):
            continue
        for side in (-1, 1):
            x = side * 18.2
            prism(poles, (x, y, .2), .09, 8.1)
            _box_faces(poles, (x - side * .62, y, 8.15), (1.25, .08, .08))
            _box_faces(poles, (x - side * 1.18, y, 8.05), (.22, .52, .16))
            if (y // 31) % 3 == 0:
                for offset in (-2.1, 2.1):
                    prism(bollards, (side * 16.85, y + offset, .18), .105, .77)
    for y in INTERSECTIONS:
        for side in (-1, 1):
            for direction in (-1, 1):
                sy, sx = y + direction * 13.6, side * 17.25
                prism(poles, (sx, sy, .18), .12, 5.2, 10)
                _box_faces(signals, (sx - side * .34, sy, 4.35), (.46, .55, 1.48))
                for lens_index, z in enumerate((4.77, 4.34, 3.91)):
                    _box_faces(green if lens_index == 2 else red, (sx - side * .59, sy, z), (.08, .29, .24))
    for name, geometry, material in (
        ("street light and signal poles", poles, mats["metal"]),
        ("traffic signal housings", signals, mats["signal"]),
        ("green traffic lenses", green, mats["greenlight"]),
        ("dark traffic lenses", red, mats["redlens"]),
        ("sidewalk bollards", bollards, mats["metal"]),
        ("street tree trunks", trunks, mats["bark"]),
        ("street tree canopies", leaves, mats["leaves"]),
    ):
        _mesh_object(name, *geometry, material, collection)


def _real_trees(collection, rng):
    """Instance the CC0 Poly Haven tree at varied scale and rotation."""
    tree_path = ASSET_DIR / "tree_small_02_1k.blend"
    if not tree_path.exists():
        return
    old = bpy.data.collections.get("TS tree prototype")
    if old:
        bpy.data.collections.remove(old)
    with bpy.data.libraries.load(str(tree_path), link=False) as (source, target):
        target.collections = ["tree_small_02_LOD1"]
    prototype = target.collections[0]
    prototype.name = "TS tree prototype"
    for side in (-1, 1):
        for index, y in enumerate(range(-90, 1810, 17)):
            if any(abs(y - cross) < 19 for cross in INTERSECTIONS) or index % 5 == 1:
                continue
            tree = bpy.data.objects.new(f"street tree {side:+d} {index:02d}", None)
            tree.instance_type = "COLLECTION"
            tree.instance_collection = prototype
            tree.location = (side * rng.uniform(18.5, 20.8), y + rng.uniform(-3.5, 3.5), .18)
            uniform_scale = rng.uniform(1.58, 2.63)
            tree.scale = (uniform_scale * rng.uniform(.9, 1.08), uniform_scale * rng.uniform(.9, 1.08), uniform_scale)
            tree.rotation_euler.z = rng.uniform(-math.pi, math.pi)
            collection.objects.link(tree)


def _storefront_details(collection, mats):
    frames, awnings, signs, benches = ([], []), ([], []), ([], []), ([], [])
    planters, shrubs, bins, racks = ([], []), ([], []), ([], []), ([], [])
    for side in (-1, 1):
        for index, y in enumerate(range(-90, 1810, 37)):
            if any(abs(y - cross) < 24 for cross in INTERSECTIONS):
                continue
            x = side * 22.82
            _box_faces(frames, (x - side * .08, y, 2.25), (.16, 3.8, 4.4))
            if index % 3 != 1:
                _box_faces(awnings, (x - side * .76, y, 4.05), (1.35, 4, .18))
            if index % 4 == 0:
                _box_faces(signs, (x - side * .18, y, 5.3), (.12, 3.15, .75))
            if index % 5 == 2:
                _box_faces(benches, (side * 18.5, y + 6, .6), (1.55, .38, .14))
                _box_faces(benches, (side * 18.75, y + 6, 1), (.12, .38, .85))
            if index % 4 == 1:
                _box_faces(planters, (side * 19.25, y - 7, .42), (1.15, 1.55, .65))
                _box_faces(shrubs, (side * 19.25, y - 7, 1.12), (1.35, 1.8, .85))
            if index % 7 == 3:
                _box_faces(bins, (side * 17.4, y + 3, .58), (.62, .62, 1.08))
            if index % 8 == 5:
                for offset in (-.7, 0, .7):
                    rx = side * 18.1
                    _box_faces(racks, (rx, y + offset, .55), (.075, .075, 1.0))
                    _box_faces(racks, (rx - side * .28, y + offset, 1.02), (.56, .075, .075))
    _mesh_object("shopfront metal frames", *frames, mats["metal"], collection)
    _mesh_object("fabric storefront awnings", *awnings, mats["awning"], collection)
    _mesh_object("abstract storefront lightboxes", *signs, mats["signlight"], collection)
    _mesh_object("street benches", *benches, mats["metal"], collection)
    _mesh_object("sidewalk planter boxes", *planters, mats["concrete"], collection)
    _mesh_object("dense planter shrubs", *shrubs, mats["leaves"], collection)
    _mesh_object("sidewalk waste bins", *bins, mats["metal"], collection)
    _mesh_object("bicycle parking racks", *racks, mats["metal"], collection)


def _people_and_parked(collection, mats, rng):
    """Add human scale and side-street traffic outside the chase corridor."""
    bodies, heads, dark_parts = ([], []), ([], []), ([], [])
    people_materials = [mats["coatblue"], mats["coatred"], mats["coatneutral"]]
    people_ids = []
    for side in (-1, 1):
        for index, y in enumerate(range(-85, 1810, 24)):
            if any(abs(y - cross) < 20 for cross in INTERSECTIONS) or index % 5 == 1:
                continue
            x = side * rng.uniform(18.1, 21.8)
            y += rng.uniform(-3.2, 3.2)
            stature = rng.uniform(.92, 1.08)
            _box_faces(bodies, (x, y, .82 * stature), (.38, .28, .86 * stature))
            people_ids.extend([index % len(people_materials)] * 6)
            # Faceted heads and separated legs stay readable in a moving wide shot.
            _box_faces(heads, (x, y, 1.48 * stature), (.28, .26, .30))
            for dx in (-.105, .105):
                _box_faces(dark_parts, (x + dx, y, .31), (.13, .15, .62))
    _mesh_object("sidewalk pedestrians", *bodies, None, collection,
                 materials=people_materials, material_ids=people_ids)
    _mesh_object("pedestrian heads", *heads, mats["skin"], collection)
    _mesh_object("pedestrian legs", *dark_parts, mats["darkcloth"], collection)

    body, cabin, glass, tyres = ([], []), ([], []), ([], []), ([], [])
    parked_materials = [mats["parkedsilver"], mats["parkedred"], mats["parkednavy"], mats["parkedwhite"]]
    parked_ids = []
    for cross_index, y in enumerate(INTERSECTIONS):
        for side in (-1, 1):
            for slot, x_abs in enumerate((35, 43, 58, 71, 83)):
                if (slot + cross_index + (side > 0)) % 3 == 1:
                    continue
                x = side * x_abs
                cy = y + (-5.6 if slot % 2 else 5.6)
                _box_faces(body, (x, cy, .55), (4.65, 1.83, .68))
                parked_ids.extend([(slot + cross_index) % len(parked_materials)] * 6)
                _box_faces(cabin, (x - .18, cy, 1.12), (2.28, 1.67, .58))
                _box_faces(glass, (x - .22, cy - .845, 1.15), (1.72, .025, .38))
                _box_faces(glass, (x - .22, cy + .845, 1.15), (1.72, .025, .38))
                for wheel_x in (-1.45, 1.38):
                    for wheel_y in (-.96, .96):
                        _box_faces(tyres, (x + wheel_x, cy + wheel_y, .38), (.62, .16, .62))
    _mesh_object("parked vehicle bodies", *body, None, collection,
                 materials=parked_materials, material_ids=parked_ids)
    _mesh_object("parked vehicle cabins", *cabin, mats["darkcloth"], collection)
    _mesh_object("parked vehicle glazing", *glass, mats["window"], collection)
    _mesh_object("parked vehicle wheels", *tyres, mats["tyre"], collection)


def build():
    """Build the static city set, replacing only this module's collection."""
    previous = bpy.data.collections.get(COLLECTION_NAME)
    if previous:
        for obj in list(previous.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(previous)
    collection = bpy.data.collections.new(COLLECTION_NAME)
    bpy.context.scene.collection.children.link(collection)
    rng = random.Random(20261217)
    mats = {
        "asphalt": _wet_asphalt(),
        "patch": _material("TS dark asphalt repairs", (.012, .017, .019), .02, .32),
        "seam": _material("TS tar crack seal", (.006, .008, .009), .05, .27),
        "manhole": _material("TS worn cast iron", (.038, .043, .044), .62, .34),
        "sidewalk": _material("TS rain darkened granite", (.19, .205, .21), .02, .38),
        "curb": _material("TS pale granite curb", (.34, .35, .35), 0, .31),
        "white": _material("TS worn traffic white", (.62, .63, .58), 0, .32),
        "yellow": _material("TS worn traffic yellow", (.69, .42, .055), 0, .34),
        "limestone": _material("TS limestone", (.31, .295, .265), 0, .53),
        "brick": _pbr_facade("TS photographed stone brick", "stone_brick_wall_001", (.22, .085, .052), .16),
        "concrete": _pbr_facade("TS photographed facade concrete", "concrete_tile_facade", (.24, .255, .26), .13),
        "blueglass": _glass("TS blue tower glass", (.032, .075, .10)),
        "charcoal": _material("TS charcoal cladding", (.045, .052, .057), .38, .22),
        "window": _glass(),
        "windowlit": _material("TS warm office windows", (.14, .095, .055), .1, .22,
                               emission=(1, .58, .27, .33)),
        "shopglass": _glass("TS shop window glass", (.055, .08, .075)),
        "metal": _material("TS street graphite metal", (.048, .055, .058), .72, .23),
        "roof": _material("TS weathered roof plant", (.115, .125, .13), .45, .47),
        "signal": _material("TS traffic signal black", (.008, .011, .012), .3, .24),
        "greenlight": _material("TS green signal", (.015, .13, .035), 0, .18,
                                emission=(.02, 1, .17, 7)),
        "redlens": _material("TS unlit signal lenses", (.09, .012, .008), 0, .22),
        "bark": _material("TS rain dark tree bark", (.085, .048, .022), 0, .72),
        "leaves": _material("TS rain green leaves", (.035, .125, .045), 0, .45),
        "awning": _material("TS ochre fabric awning", (.33, .10, .025), 0, .64),
        "signlight": _material("TS warm abstract shop signs", (.15, .055, .018), 0, .25,
                               emission=(1, .20, .035, 1.8)),
        "coatblue": _material("TS pedestrian blue coats", (.025, .09, .17), 0, .66),
        "coatred": _material("TS pedestrian rust coats", (.22, .045, .025), 0, .7),
        "coatneutral": _material("TS pedestrian neutral coats", (.17, .16, .14), 0, .72),
        "skin": _material("TS pedestrian skin", (.31, .19, .13), 0, .68),
        "darkcloth": _material("TS dark fabric", (.018, .022, .026), 0, .73),
        "tyre": _material("TS static tyre", (.008, .009, .01), 0, .78),
        "parkedsilver": _material("TS parked silver", (.22, .24, .25), .72, .22),
        "parkedred": _material("TS parked red", (.29, .018, .011), .61, .2),
        "parkednavy": _material("TS parked navy", (.012, .025, .07), .65, .19),
        "parkedwhite": _material("TS parked white", (.48, .5, .5), .55, .24),
    }
    _road(collection, mats)
    _building_shells(collection, mats, rng)
    _distant_skyline(collection, mats, rng)
    if os.getenv('AERIAL')=='1':bpy.data.objects['distant layered skyline'].hide_render=True
    _corner_shops(collection, mats, rng)
    _street_furniture(collection, mats)
    _real_trees(collection, rng)
    _storefront_details(collection, mats)
    _people_and_parked(collection, mats, rng)
    collection["coordinate_system"] = "+Y travel, +X right, Z up, road Z=0"
    collection["safe_drive_min_x"] = -15.5
    collection["safe_drive_max_x"] = 15.5
    collection["road_min_y"] = ROAD_MIN_Y
    collection["road_max_y"] = ROAD_MAX_Y
    collection["intersections"] = ",".join(str(item) for item in INTERSECTIONS)
    return None


if __name__ == "__main__":
    build()

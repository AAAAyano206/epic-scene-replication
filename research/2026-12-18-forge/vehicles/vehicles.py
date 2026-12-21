"""Film-detail pass for the two tow pickups and the police fleet.

The pass is deliberately additive. Every part is parented below an existing
vehicle root, motion, or wheel object. It does not replace a root, mutate an
action, change a source mesh, or alter the collision state. The new pieces
remain inside the existing silhouette.
"""

from __future__ import annotations

import math

import bpy
from mathutils import Vector

from stage import load
from spec import POLICE_UNDERBODY, validate


def _principled(name: str, colour, *, rough: float, metal: float = 0.0,
                coat: float = 0.0, transmission: float = 0.0,
                ior: float = 1.47):
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if bsdf.inputs.get("Coat Weight"):
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.075
    if bsdf.inputs.get("Transmission Weight"):
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if bsdf.inputs.get("IOR"):
        bsdf.inputs["IOR"].default_value = ior
    material.diffuse_color = (*colour, 1.0)
    return material


def _shape(name, parent, position, size, material, *, bevel=0.0, sides=0,
           rotation=(0.0, 0.0, 0.0)):
    return load.shape(name, position, size, material, parent, bevel, sides, rotation)


def _rod(name, parent, a, b, radius, material):
    return load.rod(name, a, b, radius, material, parent)


def _tube(name, parent, points, radius, material, *, cyclic=False):
    return load.tube(name, points, radius, material, parent, cyclic, 2)


def _pickup_bed(prefix, motion, black, chrome, liner, paint):
    # The original bed has broad unbroken planes. Corrugation and tiedowns stay
    # below the upper rail and break up the toy-like flat highlight.
    for column in range(-7, 8):
        _shape(f"{prefix}.precision.bed-rib-{column}", motion,
               (column * 0.105, -1.82, 0.72), (0.035, 0.80, 0.012),
               liner, bevel=0.005)
    for side in (-1.0, 1.0):
        for y in (-1.20, -2.35):
            _shape(f"{prefix}.precision.bed-tiedown-{side:+g}-{y:+g}", motion,
                   (side * 0.79, y, 0.99), (0.032, 0.0, 0.045), chrome,
                   bevel=0.004, sides=16, rotation=(0, math.pi / 2, 0))
        _tube(f"{prefix}.precision.tailgate-gap-{side:+g}", motion,
              [(side * 0.88, -2.66, 0.65), (side * 0.88, -2.66, 1.21)],
              0.007, black)
    _tube(f"{prefix}.precision.tailgate-lower", motion,
          [(-0.88, -2.66, 0.65), (0.88, -2.66, 0.65)], 0.007, black)
    _shape(f"{prefix}.precision.tailgate-handle", motion,
           (0, -2.672, 1.07), (0.14, 0.012, 0.027), black, bevel=0.008)
    _shape(f"{prefix}.precision.fuel-door", motion,
           (-1.082, -1.47, 1.08), (0.008, 0.105, 0.105), paint, bevel=0.008)


def _wheel_detail(prefix, car, wheel, index, iron, dark):
    # Existing wheel meshes rotate about local X. All new concentric geometry
    # therefore inherits the exact rolling phase and suspension motion. Left
    # and right source wheels mirror their local X axes, so derive the outward
    # face sign from the live hierarchy instead of assuming +X for both sides.
    root_inverse = car.root.matrix_world.inverted()
    wheel_to_root = root_inverse @ wheel.matrix_world
    centre_x = wheel_to_root.translation.x
    axle_x = (wheel_to_root.to_3x3() @ Vector((1, 0, 0))).x
    face = 1.0 if centre_x * axle_x >= 0.0 else -1.0
    # Harbor's pickup wheels use a local tyre radius of about 1.035 and the
    # previous 0.32-radius details sat entirely inside its smooth centre cap.
    # Place a full-size 0.86-radius rim immediately inside the tread face.
    _shape(f"{prefix}.precision.rim-well-{index}", wheel, (face * 0.355, 0, 0),
           (0.845, 0.0, 0.035), dark, bevel=0.012, sides=64,
           rotation=(0, math.pi / 2, 0))
    _shape(f"{prefix}.precision.rotor-{index}", wheel, (face * 0.365, 0, 0),
           (0.625, 0.0, 0.022), iron, bevel=0.008, sides=64,
           rotation=(0, math.pi / 2, 0))
    _shape(f"{prefix}.precision.hub-{index}", wheel, (face * 0.405, 0, 0),
           (0.155, 0.0, 0.030), dark, bevel=0.008, sides=32,
           rotation=(0, math.pi / 2, 0))
    for spoke in range(10):
        angle = spoke * math.tau / 10
        _rod(f"{prefix}.precision.spoke-{index}-{spoke}", wheel,
             (face * 0.397, 0.165 * math.cos(angle), 0.165 * math.sin(angle)),
             (face * 0.397, 0.735 * math.cos(angle + 0.055),
              0.735 * math.sin(angle + 0.055)), 0.035, dark)
    for radius in (0.78, 0.86):
        _tube(f"{prefix}.precision.rim-ring-{index}-{radius:g}", wheel,
              [(face * 0.397, radius * math.cos(step * math.tau / 48),
                radius * math.sin(step * math.tau / 48)) for step in range(48)],
              0.022, dark, cyclic=True)
    for lug in range(6):
        angle = lug * math.tau / 6
        _shape(f"{prefix}.precision.lug-{index}-{lug}", wheel,
               (face * 0.423, 0.205 * math.cos(angle), 0.205 * math.sin(angle)),
               (0.035, 0.0, 0.018), iron, bevel=0.004, sides=10,
               rotation=(0, math.pi / 2, 0))
    # No wheel-parented caliper. The brake carrier must not spin with the rotor.


def _pickup(car, prefix):
    motion = car.motion
    black = _principled(f"{prefix}.precision.black", (0.004, 0.005, 0.006),
                        rough=0.48, metal=0.18)
    chrome = _principled(f"{prefix}.precision.chrome", (0.34, 0.36, 0.38),
                         rough=0.16, metal=0.92)
    iron = _principled(f"{prefix}.precision.rotor-iron", (0.19, 0.20, 0.21),
                       rough=0.28, metal=0.94)
    liner = _principled(f"{prefix}.precision.bed-liner", (0.013, 0.015, 0.016),
                        rough=0.74)
    paint = _principled(f"{prefix}.precision.paint", (0.055, 0.06, 0.065),
                        rough=0.19, coat=0.82)
    wheel_metal = _principled(f"{prefix}.precision.wheel-metal", (0.025, 0.030, 0.034),
                              rough=0.24, metal=0.90)
    # Source doors already have usable panel gaps. Procedural curve seams were
    # removed after the first close-up because they protruded beyond the true
    # sheet-metal skin and read as loose wires.
    # Harbor already supplies a fitted grille, lamps and source-model wipers.
    # Duplicating those pieces created floating honeycomb and antenna-like
    # rods in 6120/0086, so this pass deliberately leaves the front face alone.
    _pickup_bed(prefix, motion, black, chrome, liner, paint)
    for index, wheel in enumerate(car.wheels):
        _wheel_detail(prefix, car, wheel, index, iron, wheel_metal)


def _police_underside(car, prefix):
    # Switchyard's existing underside assembly lives directly below car.root,
    # while the imported outer shell receives a ride-height offset on motion.
    # Match those spaces so the new frame members do not float inside the cab.
    frame = car.root
    coated = _principled(f"{prefix}.precision.coated-steel", (0.014, 0.015, 0.016),
                         rough=0.52, metal=0.64)
    steel = _principled(f"{prefix}.precision.exhaust", (0.24, 0.25, 0.25),
                        rough=0.31, metal=0.91)
    alloy = _principled(f"{prefix}.precision.cast-alloy", (0.11, 0.12, 0.12),
                        rough=0.48, metal=0.72)
    rubber = _principled(f"{prefix}.precision.bushing", (0.004, 0.005, 0.005),
                         rough=0.78)
    heat = _principled(f"{prefix}.precision.heat-shield", (0.31, 0.32, 0.32),
                       rough=0.38, metal=0.94)
    floor = _principled(f"{prefix}.precision.stamped-floor", (0.028, 0.030, 0.031),
                        rough=0.58, metal=0.48)
    for side, (x, y, z) in zip((-1, 1), POLICE_UNDERBODY["rails"]):
        _shape(f"{prefix}.precision.frame-rail-{side}", frame, (x, y, z),
               (0.075, 2.04, 0.075), coated, bevel=0.018)
    for y in POLICE_UNDERBODY["crossmembers_y"]:
        _shape(f"{prefix}.precision.crossmember-{y:+g}", frame, (0, y, 0.052),
               (0.49, 0.066, 0.030), coated, bevel=0.010)
    # A stack of separate stamped pans hides the old single uninterrupted
    # blue-grey floor without creating another monolithic rectangle.
    for slot, (y, length, width) in enumerate((
            (-1.72, 0.39, 0.68), (-1.12, 0.27, 0.61),
            (-0.55, 0.29, 0.54), (0.08, 0.32, 0.51),
            (0.73, 0.29, 0.58), (1.32, 0.24, 0.65))):
        _shape(f"{prefix}.precision.floor-pan-{slot}", frame, (0, y, 0.026),
               (width, length, 0.018), floor, bevel=0.016)
        for side in (-1, 1):
            _rod(f"{prefix}.precision.floor-rib-{slot}-{side:+g}", frame,
                 (side * width * 0.58, y - length * 0.72, 0.012),
                 (side * width * 0.58, y + length * 0.72, 0.012),
                 0.011, coated)
        for side in (-1, 1):
            for end in (-1, 1):
                _shape(f"{prefix}.precision.floor-fastener-{slot}-{side:+g}-{end:+g}",
                       frame, (side * width * 0.84, y + end * length * 0.78, 0.008),
                       (0.016, 0.0, 0.008), steel, bevel=0.002, sides=8)
    _shape(f"{prefix}.precision.fuel-tank", frame, POLICE_UNDERBODY["fuel_tank"],
           (0.44, 0.52, 0.075), coated, bevel=0.045)
    _shape(f"{prefix}.precision.engine-sump", frame, POLICE_UNDERBODY["engine_sump"],
           (0.37, 0.44, 0.070), alloy, bevel=0.040)
    _shape(f"{prefix}.precision.rear-differential", frame, POLICE_UNDERBODY["rear_diff"],
           (0.25, 0.0, 0.14), alloy, bevel=0.025, sides=32,
           rotation=(0, math.pi / 2, 0))
    _rod(f"{prefix}.precision.driveshaft", frame, (0, -1.33, 0.034),
         (0, 1.12, 0.034), 0.034, steel)
    _tube(f"{prefix}.precision.exhaust-main", frame,
          [(0.29, 1.55, 0.030), (0.31, 0.42, 0.026),
           (0.44, -0.70, 0.026), (0.48, -2.25, 0.036)], 0.028, steel)
    _shape(f"{prefix}.precision.catalyst", frame, (0.30, 0.55, 0.032),
           (0.082, 0.0, 0.22), steel, bevel=0.014, sides=24,
           rotation=(math.pi / 2, 0, 0))
    _shape(f"{prefix}.precision.heatshield", frame, (0.30, -0.12, 0.018),
           (0.26, 0.61, 0.009), heat, bevel=0.011)
    for axle_y in (-1.49, 1.48):
        _rod(f"{prefix}.precision.axle-{axle_y:+g}", frame,
             (-0.78, axle_y, 0.080), (0.78, axle_y, 0.080), 0.035, alloy)
        for side in (-1, 1):
            _rod(f"{prefix}.precision.control-arm-{axle_y:+g}-{side:+g}", frame,
                 (side * 0.36, axle_y - 0.28, 0.055),
                 (side * 0.79, axle_y, 0.090), 0.026, alloy)
            _rod(f"{prefix}.precision.damper-{axle_y:+g}-{side:+g}", frame,
                 (side * 0.74, axle_y, 0.090),
                 (side * 0.58, axle_y + 0.08, 0.27), 0.027, coated)
            for ring in range(6):
                z = 0.082 + ring * 0.031
                _tube(f"{prefix}.precision.spring-{axle_y:+g}-{side:+g}-{ring}", frame,
                      [(side * 0.62 + 0.055 * math.cos(a), axle_y + 0.055 * math.sin(a), z)
                       for a in [i * math.tau / 20 for i in range(21)]],
                      0.008, steel, cyclic=True)
            _shape(f"{prefix}.precision.bushing-{axle_y:+g}-{side:+g}", frame,
                   (side * 0.36, axle_y - 0.28, 0.055), (0.050, 0.0, 0.030),
                   rubber, bevel=0.004, sides=20, rotation=(0, math.pi / 2, 0))
def dress(cars, vault, scene, state, frames, track) -> None:
    """Add photographic substructure without changing any simulated state."""
    del vault, scene, state, frames, track
    validate()
    before = {index: car.root.matrix_world.copy() for index, car in cars.items()}
    counts = {"pickup": 0, "police": 0}
    for index, car in cars.items():
        if car.root.get("forge_precision_v1"):
            continue
        prefix = car.root.name
        if car.kind in {"gold", "blue"}:
            _pickup(car, prefix)
            counts["pickup"] += 1
        elif car.kind == "police":
            # Do not add independent door or windscreen curves to the accident
            # cars. They cannot follow the structure solver's local crumpling
            # and appeared as two needles after the shell folded.
            if car.index >= 11:
                _police_underside(car, prefix)
            counts["police"] += 1
        else:
            continue
        car.root["forge_precision_v1"] = True
    bpy.context.view_layer.update()
    for index, matrix in before.items():
        if cars[index].root.matrix_world != matrix:
            raise AssertionError(f"precision vehicle pass changed root {index}")
    print("FORGE_PRECISION_VEHICLES", counts, flush=True)

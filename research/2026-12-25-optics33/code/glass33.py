"""glass33.py - Blender 4.5.3 Cycles thin automotive-pane material.

Call ``install(mat, pane, transmission=0.92, roughness=0.016)`` from Blender.
Only the node tree of the supplied material is changed.  The model is one
air/glass interface: Fresnel reflection plus straight-through transmission,
not a solid refractive slab, so there is no second surface to reflect twice.
"""

import math
import bpy

__all__ = ["install"]

IOR = 1.50
EDGE_GAIN = {"front": 0.06, "side": 0.12}
_F0 = ((IOR - 1.0) / (IOR + 1.0)) ** 2


def _node(nodes, node_type, name, location):
    node = nodes.new(node_type)
    node.name = node.label = name
    node.location = location
    return node


def install(mat, pane, transmission=0.92, roughness=0.016):
    """Replace *mat*'s node tree with a single-interface thin glass shader."""
    if not isinstance(mat, bpy.types.Material):
        raise TypeError("mat must be a bpy.types.Material")
    if pane not in EDGE_GAIN:
        raise ValueError("pane must be 'front' or 'side'")
    if isinstance(transmission, bool) or isinstance(roughness, bool):
        raise TypeError("transmission and roughness must be numbers")
    try:
        transmission = float(transmission)
        roughness = float(roughness)
    except (TypeError, ValueError) as exc:
        raise TypeError("transmission and roughness must be numbers") from exc
    if not math.isfinite(transmission) or not 0.0 <= transmission <= 1.0:
        raise ValueError("transmission must be finite and in [0, 1]")
    if not math.isfinite(roughness) or not 0.0 <= roughness <= 1.0:
        raise ValueError("roughness must be finite and in [0, 1]")

    mat.use_nodes = True
    if hasattr(mat, "use_transparent_shadow"):
        mat.use_transparent_shadow = True
    tree = mat.node_tree
    if tree is None:
        raise RuntimeError("the material has no node tree")
    tree.nodes.clear()
    nodes, links = tree.nodes, tree.links

    output = _node(nodes, "ShaderNodeOutputMaterial", "Glass33 Output", (900, 80))
    output.is_active_output = True
    mix = _node(nodes, "ShaderNodeMixShader", "Glass33 Thin Sheet", (660, 80))
    transmit = _node(nodes, "ShaderNodeBsdfTransparent", "Glass33 Transmission", (360, 240))
    transmit.inputs["Color"].default_value = (transmission,) * 3 + (1.0,)

    glossy = None
    for node_type in ("ShaderNodeBsdfAnisotropic", "ShaderNodeBsdfGlossy"):
        try:
            glossy = _node(nodes, node_type, "Glass33 Single Reflection", (360, -180))
            break
        except (RuntimeError, TypeError):
            pass
    if glossy is None:
        raise RuntimeError("this Blender build has no Glossy BSDF node")
    if hasattr(glossy, "distribution"):
        try:
            glossy.distribution = "GGX"
        except (AttributeError, TypeError, ValueError):
            pass
    glossy.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    glossy.inputs["Roughness"].default_value = roughness

    # True air/glass Fresnel reflectance (F0 = 0.04 at normal incidence).
    fresnel = _node(nodes, "ShaderNodeFresnel", "Glass33 Air-Glass Fresnel", (-700, 300))
    fresnel.inputs["IOR"].default_value = IOR

    # Art-directed micro-bevel edge term: extra reflection at grazing view.
    facing = _node(nodes, "ShaderNodeLayerWeight", "Glass33 Grazing Facing", (-700, 40))
    facing.inputs["Blend"].default_value = 0.5
    face_pow = _node(nodes, "ShaderNodeMath", "Glass33 Edge Power", (-470, 40))
    face_pow.operation = "POWER"
    links.new(facing.outputs["Facing"], face_pow.inputs[0])
    face_pow.inputs[1].default_value = 3.0
    edge_gain = _node(nodes, "ShaderNodeMath", "Glass33 Edge Gain", (-250, 40))
    edge_gain.operation = "MULTIPLY"
    links.new(face_pow.outputs[0], edge_gain.inputs[0])
    edge_gain.inputs[1].default_value = EDGE_GAIN[pane]
    edge_add = _node(nodes, "ShaderNodeMath", "Glass33 Edge Factor", (-30, 40))
    edge_add.operation = "ADD"
    links.new(edge_gain.outputs[0], edge_add.inputs[0])
    edge_add.inputs[1].default_value = 1.0
    reflect = _node(nodes, "ShaderNodeMath", "Glass33 Enhanced Fresnel", (210, 120))
    reflect.operation = "MULTIPLY"
    reflect.use_clamp = True
    links.new(fresnel.outputs["Fac"], reflect.inputs[0])
    links.new(edge_add.outputs[0], reflect.inputs[1])

    # Shadow rays always take the transparent branch: no opaque window shadow.
    light_path = _node(nodes, "ShaderNodeLightPath", "Glass33 Light Path", (-700, -300))
    not_shadow = _node(nodes, "ShaderNodeMath", "Glass33 Shadow Transparent", (-470, -300))
    not_shadow.operation = "SUBTRACT"
    not_shadow.inputs[0].default_value = 1.0
    links.new(light_path.outputs["Is Shadow Ray"], not_shadow.inputs[1])
    gate = _node(nodes, "ShaderNodeMath", "Glass33 Reflection Gate", (440, 30))
    gate.operation = "MULTIPLY"
    gate.use_clamp = True
    links.new(reflect.outputs[0], gate.inputs[0])
    links.new(not_shadow.outputs[0], gate.inputs[1])

    links.new(gate.outputs[0], mix.inputs[0])
    links.new(transmit.outputs["BSDF"], mix.inputs[1])
    links.new(glossy.outputs["BSDF"], mix.inputs[2])
    links.new(mix.outputs["Shader"], output.inputs["Surface"])

    return {
        "ok": True,
        "module": "glass33",
        "material": mat.name,
        "pane": pane,
        "transmission": transmission,
        "roughness": roughness,
        "ior": IOR,
        "fresnel_f0": _F0,
        "edge_gain": EDGE_GAIN[pane],
        "node_count": len(nodes),
        "model": "single-interface thin sheet, air/glass Fresnel",
        "normal_transmission": transmission * (1.0 - _F0),
        "transparent_shadow": True,
        "double_reflections_suppressed": True,
    }

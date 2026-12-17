"""Render-time finishing for the dense Switchyard street.

The street module owns static geometry and parked traffic.  This hook only
adjusts shader response after construction, so the breakable-prop layer never
duplicates a kerb, façade or parked car.
"""
import bpy


def _set(material_name,roughness,metallic=None):
    material=bpy.data.materials.get(material_name)
    if material is None or not material.use_nodes:return
    shader=material.node_tree.nodes.get('Principled BSDF')
    if shader is None:return
    shader.inputs['Roughness'].default_value=roughness
    if metallic is not None:shader.inputs['Metallic'].default_value=metallic


def dress():
    _set('SY wet aggregate sidewalk',.54)
    _set('SY stained curb stone',.61)
    _set('SY dark street iron',.31,.74)
    _set('SY parked tyre',.82,0.0)
    _set('SY worn road white',.46)
    _set('SY worn road yellow',.44)

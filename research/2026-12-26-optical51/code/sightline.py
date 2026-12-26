"""Make the renderer trace to a fresh angular GS view from this exact observer.

A flat distant surface preserves rays from one eye point. This does not
recover stereo disparity, unseen geometry, or an all-direction light probe.
"""
import bpy
from pathlib import Path

def install(scene,cam,mode,index):
    src=Path('observers')/mode/f'{index}.png'
    image=bpy.data.images.load(str(src.resolve()))
    close=mode=='gscab'
    floor=bpy.data.objects['asphalt'];floor.visible_transmission=False
    if close:
        floor.visible_camera=False;floor.visible_glossy=False
    else:
        scene.node_tree.nodes['street'].image=image
    old=bpy.data.objects.get('sightline')
    if old:
        mesh=old.data;bpy.data.objects.remove(old,do_unlink=True);bpy.data.meshes.remove(mesh)
    bpy.context.view_layer.update()
    fr=cam.data.view_frame(scene=scene)
    xmin,xmax=min(v.x for v in fr),max(v.x for v in fr)
    ymin,ymax=min(v.y for v in fr),max(v.y for v in fr)
    z=fr[0].z;fac=-55./z
    verts=[(x*fac,y*fac,-55.) for x,y in [(xmin,ymin),(xmax,ymin),(xmax,ymax),(xmin,ymax)]]
    mesh=bpy.data.meshes.new('sightline')
    mesh.from_pydata(verts,[],[(0,1,2,3)]);mesh.update()
    layer=mesh.uv_layers.new(name='camera')
    for p,c in zip(layer.data,[(0,0),(1,0),(1,1),(0,1)]):p.uv=c
    card=bpy.data.objects.new('sightline',mesh);scene.collection.objects.link(card)
    card.matrix_world=cam.matrix_world.copy()
    card.visible_camera=close;card.visible_diffuse=False;card.visible_shadow=False
    card.visible_glossy=False;card.visible_transmission=True
    mat=bpy.data.materials.get('observer') or bpy.data.materials.new('observer')
    mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear();add=nt.nodes.new;link=nt.links.new
    im=add('ShaderNodeTexImage');im.image=image
    mix=add('ShaderNodeMixShader');em=add('ShaderNodeEmission');tr=add('ShaderNodeBsdfTransparent')
    out=add('ShaderNodeOutputMaterial')
    link(im.outputs[0],em.inputs[0]);link(im.outputs[1],mix.inputs[0]);link(tr.outputs[0],mix.inputs[1])
    link(em.outputs[0],mix.inputs[2]);link(mix.outputs[0],out.inputs[0])
    mat.cycles.emission_sampling='NONE';mesh.materials.append(mat)

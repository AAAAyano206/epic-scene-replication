"""Finite backdrop with a matched pavement footprint. No double lighting."""
# Close the floor at the panorama's sightline instead of painting the horizon onto a plane.
bpy.ops.mesh.primitive_cylinder_add(vertices=512,radius=25,depth=240,end_fill_type='NOTHING',location=(0,0,119.99))
shell=bpy.context.object;shell.name='Hangar exterior / finite projection'
shell.pass_index=0;shell.visible_diffuse=False;shell.visible_shadow=False;shell.visible_volume_scatter=False
sm=bpy.data.materials.new('Surveyed perimeter');sm.use_nodes=True;sm.pass_index=0
sm.cycles.emission_sampling='NONE'
shell.data.materials.append(sm)
t=sm.node_tree;ns=t.nodes;link=t.links.new
p=ns.new('ShaderNodeNewGeometry');pos=ns.new('ShaderNodeVectorMath');pos.operation='SUBTRACT'
link(p.outputs['Position'],pos.inputs[0]);pos.inputs[1].default_value=(0,0,1.58)
cc=sky(ns,t.links,pos.outputs[0]);radiance=ns.new('ShaderNodeEmission')
link(cc,radiance.inputs[0]);link(radiance.outputs[0],ns['Material Output'].inputs[0])

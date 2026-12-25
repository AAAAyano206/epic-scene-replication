"""R36 lighting/material retake. Same camera, ground, HDR map, geometry and vehicle load for every comparison."""
def retake():
    import bpy
    changed=[]
    def constant(sh,key,val):
        slot=sh.inputs[key]
        for edge in list(slot.links):sh.id_data.links.remove(edge)
        slot.default_value=val
    def noise_gain(mat,inp,scale,amp,lift):
        t=mat.node_tree;ns=t.nodes;link=t.links.new
        s=principled(mat).inputs[inp];src=s.links[0].from_socket if s.is_linked else None
        coords=ns.new('ShaderNodeNewGeometry');noise=ns.new('ShaderNodeTexNoise')
        link(coords.outputs['Position'],noise.inputs[0]);noise.inputs['Scale'].default_value=scale;noise.inputs['Detail'].default_value=5.1
        mul=ns.new('ShaderNodeMath');mul.operation='MULTIPLY_ADD'
        link(noise.outputs['Fac'],mul.inputs[0]);mul.inputs[1].default_value=amp;mul.inputs[2].default_value=lift
        if inp=='Base Color':
            n=ns.new('ShaderNodeVectorMath');n.operation='SCALE'
            if src:link(src,n.inputs[0])
            else:n.inputs[0].default_value=s.default_value[:3]
            link(mul.outputs[0],n.inputs['Scale']);link(n.outputs[0],s)
        else:link(mul.outputs[0],s)
    # The first pass stacked a full dielectric lobe on another glossy, dielectric base.
    # Keep clearcoat, lower the substrate specular, introduce spatially correlated surface variation.
    s=principled(paint)
    constant(s,'Specular IOR Level',.14)
    constant(s,'Base Color',(.010,.0104,.011,1.))
    constant(s,'Metallic',.064)
    noise_gain(paint,'Coat Roughness',41.,.068,.033)
    noise_gain(paint,'Roughness',12.,.154,.235)
    noise_gain(paint,'Base Color',106.,.66,.74)
    for name,amp,lift in [('tyre-wall',1.1,1.04),('shoulder-contact',1.07,1.08),('Brushed cut face',.25,.5),('Brake friction surface',.38,1.29),('Wheel graphite',.41,1.36)]:
        mat=bpy.data.materials.get(name)
        if mat:
            noise_gain(mat,'Base Color',52.,amp,lift);changed.append(name)
    for mat in bpy.data.materials:
        if mat.name.startswith('C-SiC'):noise_gain(mat,'Base Color',55.,.3,1.31)
        if mat.name in ('Caliper_Color','Red_Glass','0021_DarkRed_2'):
            sh=principled(mat)
            constant(sh,'Base Color',(.237,.008,.004,1.))
            if mat.name!='Caliper_Color':
                constant(sh,'Emission Strength',.092)
                constant(sh,'Coat Weight',.72)
                constant(sh,'Coat Roughness',.092)
        if mat.name in ('Gloss_Black','Black_Parts','Meshesblack0111_diff','Meshesblack0211_diff','Meshesblack1Mat'):
            sh=principled(mat)
            if sh:constant(sh,'Base Color',(.016,.017,.018,1.))
    # Retain real line-of-sight through each pane, attenuating multi-window paths.
    for ob,col,trans in [('Object_273',.63,.843),('Object_277',.235,.907)]:
        t=bpy.data.objects[ob].material_slots[0].material.node_tree
        t.nodes['Glass33 Single Reflection'].inputs[0].default_value=(col,col,col,1)
        for n in t.nodes:
            if n.type=='BSDF_TRANSPARENT' and not n.inputs[0].is_linked:
                n.inputs[0].default_value=(trans*.971,trans,trans*.986,1)
    sc.view_settings.look='AgX - Medium Low Contrast'
    sc.view_settings.exposure=a.exposure-.05
    (dest/'retake.json').write_text(json.dumps(dict(look=sc.view_settings.look,ev=sc.view_settings.exposure,parts=changed),indent=1))
retake()

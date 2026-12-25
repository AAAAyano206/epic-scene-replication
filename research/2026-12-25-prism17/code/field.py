"""Apply a single fitted black-wheel response to all views in the optical scene."""
def field17():
    import bpy,json
    spec=json.loads((here.parent/('field-'+glass17+'.json')).read_text())
    found={}
    for mat in bpy.data.materials:
        if mat==rotor or mat.name.startswith('C-SiC'):key='disc'
        elif mat.name in ('tyre-wall','shoulder-contact'):key='tire'
        elif mat.name=='Brushed cut face':key='spoke'
        else:continue
        sh=principled(mat)
        base=sh.inputs['Base Color'];gain=spec[key]
        if base.is_linked:
            tree=mat.node_tree;mul=tree.nodes.new('ShaderNodeVectorMath');mul.operation='SCALE'
            mul.inputs['Scale'].default_value=gain
            tree.links.new(base.links[0].from_socket,mul.inputs[0])
            tree.links.new(mul.outputs['Vector'],base)
        else:base.default_value=(*[min(1,x*gain) for x in base.default_value[:3]],1)
        found[mat.name]=key
    assert set(found.values())=={'disc','tire','spoke'},found
    (dest/'field.json').write_text(json.dumps(dict(spec=spec,applied=found),indent=1)+'\n')
field17()

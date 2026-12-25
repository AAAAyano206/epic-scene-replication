"""Fix the previous additive world translation, then check both axles against measured vertices."""
def contact_source(path,legacy):
    text=path.read_text()
    if legacy:return text
    for old,new in [('_parallax_translate_world_z(obj, drops[key])','_parallax_translate_world_z(obj, -drops[key])'),
                    ('_parallax_translate_world_z(obj, mean_drop)','_parallax_translate_world_z(obj, -mean_drop)'),
                    ('name.startswith("Center shield")','name.startswith(("Center shield", "Enamel"))')]:
        if text.count(old)!=1:raise ValueError(old)
        text=text.replace(old,new)
    return text

def audit_axles(legacy):
    bpy.context.view_layer.update()
    result={'legacy':legacy,'wheels':{},'exhaust':[]}
    def axis(o):
        a=np.array([tuple(o.matrix_world@v.co) for v in o.data.vertices])
        return float((a[:,2].min()+a[:,2].max())*.5)
    for spec in _PARALLAX_WHEELS:
        key=spec['key'];left=key.endswith('left');fr=spec['front']
        label=('Front' if fr else 'Rear')+(' L' if left else ' R')
        parts=['disc','boss','fine gold bevel']
        expected=spec['radius']-(fd11 if fr else rd11)
        zs={name:axis(bpy.data.objects[label+' '+name]) for name in parts}
        orig=min((bpy.data.objects[name] for name in _PARALLAX_ORIGINAL_WHEEL_ASSEMBLIES),key=lambda ob:np.linalg.norm(np.subtract(_parallax_world_centroid(ob),spec['center'])))
        axes=axis(orig)
        result['wheels'][key]=dict(target_z_m=expected,original_z_m=axes,generated_z_m=zs,
            maximum_error_mm=round(1000*max(abs(z-expected) for z in zs.values()),5),
            mismatch_to_original_mm=round(1000*abs(axes-zs['disc']),5))
    for ob in sc.objects:
        if ob.name.startswith('Exhaust rolled rim'):
            result['exhaust'].append(round((axis(ob)-(.5245-drop11))*1000,5))
    assert len(result['exhaust'])==2
    if not legacy:
        assert max(e['maximum_error_mm'] for e in result['wheels'].values())<.02,result
        assert max(abs(e) for e in result['exhaust'])<.02
    print('AXLES', [v['maximum_error_mm'] for v in result['wheels'].values()],result['exhaust'],flush=True)
    (dest/'alignment.json').write_text(json.dumps(result,indent=1)+'\n')

"""Shade the entire 2012 vehicle in the recovered street hemispheres."""
import bpy,numpy as np,json
from mathutils import Matrix
from pathlib import Path
from glazing import slab

def setup_stage(scene,world,ob,mats,mode,dst):
    scene.render.resolution_x=1440;scene.render.resolution_y=810
    scene.render.film_transparent=True
    scene.use_nodes=True
    tree=scene.node_tree;tree.nodes.clear()
    rl=tree.nodes.new('CompositorNodeRLayers');img=tree.nodes.new('CompositorNodeImage')
    img.name='street';mix=tree.nodes.new('CompositorNodeAlphaOver');out=tree.nodes.new('CompositorNodeComposite')
    tree.links.new(img.outputs['Image'],mix.inputs[1]);tree.links.new(rl.outputs['Image'],mix.inputs[2])
    tree.links.new(mix.outputs[0],out.inputs[0])
    env=world.node_tree.nodes.new('ShaderNodeTexEnvironment');env.name='probe'
    sky=world.node_tree.nodes.get('Background')
    world.node_tree.links.new(env.outputs[0],sky.inputs[0]);sky.inputs[1].default_value=1.10
    bpy.ops.mesh.primitive_plane_add(size=180,location=(0,0,0))
    bed=bpy.context.object;bed.name='asphalt';bed.is_shadow_catcher=True
    ground=bpy.data.materials.new('road');ground.use_nodes=True
    ground.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.81
    bed.data.materials.append(ground)
    data=json.load(open('out/measure/result.json'))
    paint=mats['paint'].node_tree.nodes.get('Principled BSDF')
    integrated=mode not in ('control','clear')
    # No source image is bound as a texture to the new vehicle.
    rgb=np.array(data['base' if integrated else 'mixed'])
    paint.inputs['Base Color'].default_value=(*(rgb*2.25),1.)
    paint.inputs['Coat Weight'].default_value=.86
    paint.inputs['Coat Roughness'].default_value=.105
    paint.inputs['Metallic'].default_value=.42
    paint.inputs['Roughness'].default_value=.265
    audit={}
    for key,h in [('windshield',.005),('glass',.004)]:
        mat=mats[key];nt=mat.node_tree;nt.nodes.clear()
        out=nt.nodes.new('ShaderNodeOutputMaterial')
        abscoef=np.array([27.,12.,19.] if key=='windshield' else [56.,28.,38.])
        angles=np.array([0.,30.,50.,65.,76.,84.])*np.pi/180
        ray=np.stack([np.sin(angles),np.zeros_like(angles),-np.cos(angles)],1)
        normal=np.broadcast_to([0.,0.,1.],ray.shape).copy()
        res=slab(np.zeros_like(ray),ray,normal,h,1.52,abscoef)
        ideal=slab(np.zeros_like(ray),ray,normal,h,1.52,np.zeros(3))
        c=np.sqrt(res['T'][0]/ideal['T'][0])
        audit[key]=dict(R=res['R'].tolist(),T=res['T'].tolist(),offset_mm=(res['origin'][:,0]*1000).tolist(),tint=c.tolist())
        if mode=='control':
            n=nt.nodes.new('ShaderNodeBsdfTransparent')
            n.inputs['Color'].default_value=(*c,1)
        else:
            # Actual double-boundary refraction on the solidified pane.
            n=nt.nodes.new('ShaderNodeBsdfGlass')
            n.inputs['Color'].default_value=(*c,1)
            n.inputs['Roughness'].default_value=.014
            n.inputs['IOR'].default_value=1.52
        nt.links.new(n.outputs[0],out.inputs['Surface'])
    if mode not in ('control','clear','separate'):
        from trim import supplement
        if mode in ('balanced','free','macro','macrofree','finish','retake','second','final','wet','fit','cab','chassis','repeat','reproject','relane','recab','retread','basecab','gsarc','gslane','gscab'):
            wheels=mats['wheel_log']
            pts=[(w['center'][0],w['center'][2]-w['measured_radius']+w['sink']) for w in wheels]
            slope,drop=np.polyfit(*zip(*pts),1)
            for prop in supplement(mats,drop=drop):
                for vert in prop.data.vertices:vert.co.z-=vert.co.x*slope
        else:supplement(mats)
    if mode in ('finish','lane','rigid','testlight','retake','second','final','wet','fit','reproject','relane','recab','retread','basecab','gsarc','gslane','gscab'):
        from detail import enrich
        enrich(mats,ob,mode)
    if mode in ('fit','final','wet','repeat','cab','reproject','relane','recab','retread','basecab','gsarc','gslane','gscab'):
        from lights import install
        from rubberskin import add_tread
        install(mats,ob)
        add_tread(ob['tire'],mats['wheel_log'])
        if mode!='fit':sky.inputs[1].default_value=2.32
    audit.update(base=rgb.tolist(),mode=mode)
    return audit
def street(i,scene,cam,world,ob,mats,mode,dst):
    contained=mode.startswith('safezone')
    if contained:mode='lens'+mode[8:]
    lens=mode in ('lensarc','lenslane','lenscab')
    if lens:mode='gs'+mode[4:]
    if not scene.use_nodes:
        audit=setup_stage(scene,world,ob,mats,mode,dst)
        if lens:
            from lampshell import install as taillamp
            taillamp(ob,mats,contained);audit['rear_insert']=True;audit['bvh_mask']=contained
        (dst/f'optics-{i}.json').write_text(json.dumps(audit,indent=1)+'\n')
    street='lane' if mode in ('lane','second','wet','relane','gslane') else 'arc'
    root=Path('plates')/street
    rec=json.load(open(root/'cams.json'))[i-1]
    cam.matrix_world=Matrix(rec['mat']);cam.data.lens=rec['focal'];cam.data.shift_x=rec['shiftx'];cam.data.shift_y=rec['shifty']
    path=lambda suffix:str((root/f'{i}-{suffix}').resolve())
    name='hybrid.hdr' if mode in ('retake','second','final','wet','fit','cab','reproject','relane','recab','retread','basecab','gsarc','gslane','gscab') else 'full.hdr'
    sky=world.node_tree.nodes['probe'];sky.image=bpy.data.images.load(path(name))
    scene.node_tree.nodes['street'].image=bpy.data.images.load(path('street.png'))
    pavement=bpy.data.materials.get('road')
    pavement.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*rec['road'],1.)
    if mode in ('zoom','zoomzero','macro','macrofree','repeat','retread'):
        from mathutils import Vector
        scene.render.film_transparent=False
        bpy.data.objects['asphalt'].is_shadow_catcher=False
        nt=pavement.node_tree
        if not nt.nodes.get('pebble'):
            n=nt.nodes.new('ShaderNodeTexNoise');n.name='pebble';n.inputs['Scale'].default_value=280.
            uv=nt.nodes.new('ShaderNodeTexCoord')
            nt.links.new(uv.outputs['Object'],n.inputs[0])
            b=nt.nodes.new('ShaderNodeBump');b.inputs['Distance'].default_value=.0025
            b.inputs['Strength'].default_value=.6
            nt.links.new(n.outputs[0],b.inputs['Height'])
            nt.links.new(b.outputs[0],nt.nodes['Principled BSDF'].inputs['Normal'])
        eye,aim,f=[
            ((1.82,2.38,.385),(1.46,.805,.317),40),
            ((1.458,1.63,.107),(1.458,.857,.063),68),
            ((2.28,1.27,.112),(1.458,.806,.078),60),
            ((-1.73,2.36,.389),(-1.33,.796,.317),40),
            ((-1.332,1.609,.107),(-1.332,.841,.063),68),
            ((-2.18,1.23,.117),(-1.332,.791,.078),60)][i-1]
        cam.location=Vector(eye);cam.rotation_euler=(Vector(aim)-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.lens=f;cam.data.shift_x=0.;cam.data.shift_y=0.

    if mode in ('cab','recab','basecab','gscab'):
        from mathutils import Vector
        scene.render.film_transparent=False
        bpy.data.objects['asphalt'].is_shadow_catcher=False
        eye,aim,f=[
            ((3.23,1.68,1.55),(.12,.07,1.019),58),
            ((.465,2.272,1.348),(-.18,.26,1.01),49),
            ((-.59,-.072,1.18),(.7,.18,.934),20),
            ((-.447,-2.10,1.27),(.17,.10,.972),39),
            ((2.93,1.35,.819),(2.15,.61,.706),56),
            ((-3.233,1.577,1.087),(-2.04,.55,.82),57)][i-1]
        cam.location=Vector(eye);cam.rotation_euler=(Vector(aim)-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.lens=f;cam.data.shift_x=0.;cam.data.shift_y=0.

    if mode in ('recab','reproject','relane'):
        from relief import install
        install(scene,mode,i,dst)

    if mode in ('gsarc','gslane','gscab'):
        from sightline import install
        install(scene,cam,mode,i)

"""Short plates of H3-generated concrete dust, emitting from impact sites.
Only the dust uses H3. The camera and vehicles are fully unaffected.
"""
from pathlib import Path
import sys
import numpy as np

def fracture_sites():
    import json
    root=Path(__file__).resolve().parents[1]
    events=json.loads((root/'impact/events.json').read_text())
    sites=[]
    for e in sorted(events,key=lambda x:-x['count']):
        if e['count']<3 or any(abs(t-e['t'])<.38 for t,*_ in sites):continue
        x,y,*_=e['point']
        sites.append((e['t'],(x,y,.045),min(6.,3.4+.14*e['count']),.27))
    for e in json.loads((root/'physics/events.json').read_text()):
        if e['impulse']>6500 and e['b'].startswith('police'):
            x,y,*_=e['point']
            sites.append((e['t'],(x,y,.05),5.2,.22))
    return sites

def extract(dst):
    import cv2 as cv
    cv.setNumThreads(1);dst.mkdir(parents=True,exist_ok=True)
    cap=cv.VideoCapture(str(Path(__file__).resolve().parents[1]/'takes/quartz.mp4'))
    for i in range(75):
        ok,im=cap.read();assert ok
        if i%2:continue
        im=cv.resize(im,(672,384),interpolation=cv.INTER_AREA)
        mask=np.clip(np.minimum(np.arange(672),np.arange(671,-1,-1))/80.,0,1)
        fade=min(1.,i/7,(74-i)/32.)
        opacity=np.clip(cv.cvtColor(im,cv.COLOR_BGR2GRAY).astype('f')-8,0,255)
        density=np.uint8(opacity*mask[None,:]*fade)
        cv.imwrite(str(dst/f'{i//2+1:04d}.png'),density)
    cap.release()
def install(scene,cam,root,frames,hz):
    if hz!=24:return
    import bpy
    from stage import load
    base=Path(root)/'0001.png'
    if not base.is_file():return
    image=bpy.data.images.load(str(base),check_existing=False)
    image.source='SEQUENCE';image.colorspace_settings.name='Non-Color'
    for k,(t,pos,width,alpha) in enumerate(fracture_sites()):
        first=int(round(t*24))-1
        if frames[-1]<first or frames[0]>first+39:continue
        mesh=bpy.data.meshes.new('Mortar')
        w=width/2;h=width*4/7
        mesh.from_pydata([(-w,0,-.115*h),(w,0,-.115*h),(w,0,.885*h),(-w,0,.885*h)],[],[(0,1,2,3)])
        mesh.uv_layers.new(name='plate').data.foreach_set('uv',np.float32([0,0,1,0,1,1,0,1]))
        ob=load.link('Fracture dust',mesh,None,pos)
        c=ob.constraints.new('LOCKED_TRACK');c.target=cam;c.track_axis='TRACK_NEGATIVE_Y';c.lock_axis='LOCK_Z'
        ob.visible_shadow=False;ob.visible_diffuse=False;ob.visible_volume_scatter=False
        m=bpy.data.materials.new('Pale aggregate');m.use_nodes=True
        n=m.node_tree.nodes;n.clear();L=m.node_tree.links.new
        layer=n.new('ShaderNodeTexImage');layer.image=image;layer.extension='CLIP'
        u=layer.image_user;u.frame_start=first;u.frame_duration=38;u.use_auto_refresh=True
        u.use_cyclic=False
        op=n.new('ShaderNodeMath');op.operation='MULTIPLY';op.inputs[1].default_value=alpha
        L(layer.outputs['Color'],op.inputs[0])
        glow=n.new('ShaderNodeEmission');glow.inputs[0].default_value=(.64,.587,.509,1);glow.inputs[1].default_value=.78
        mix=n.new('ShaderNodeMixShader');L(op.outputs[0],mix.inputs[0]);L(n.new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1]);L(glow.outputs[0],mix.inputs[2])
        L(mix.outputs[0],n.new('ShaderNodeOutputMaterial').inputs[0]);mesh.materials.append(m)
if __name__=='__main__':extract(Path(sys.argv[1]))

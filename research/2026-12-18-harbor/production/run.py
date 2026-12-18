"""Blender entry. Reuse the production camera and state, with explicit one-step variants."""
import sys,os,runpy
from pathlib import Path
import bpy,numpy as np
H=Path(os.environ['HARBOR'])
S=Path(os.environ['ROOTPACK'])
sys.path[:0]=[str(H/'production'),str(S)]
import district
from street import street
from stage import kerb
from camera import path
from vehicles import fleet
import time,faulthandler
faulthandler.dump_traceback_later(160,repeat=True)
def optimized_object(name,verts,faces,material,collection,materials=None,material_ids=None):
    mesh=bpy.data.meshes.new(name+' mesh')
    mesh.from_pydata(verts,[],faces)
    if materials:
        for m in materials:mesh.materials.append(m)
        if material_ids:mesh.polygons.foreach_set("material_index",np.asarray(material_ids,dtype='i'))
    else:mesh.materials.append(material)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    return obj
street._mesh_object=optimized_object
v=int(os.environ.get('VERSION',1))
old=kerb.dress
def finish():
    old()
    print('RIG_CITY',time.time(),flush=True)
    for _ in range(200):
        if all((H/'stills'/(n+'.png')).exists() for n in ('market','bank','atrium','tower','rooms','foundry')):break
        time.sleep(3)
    district.build(H,v)
kerb.dress=finish
dolly=runpy.run_path(str(H/'atlas/new-camera.py'))['harbor_dolly']
original=path.camera
def call(state,t,events,proof=False):
    if proof=='dolly':return dolly(state,t)
    if proof=='hero':
        from finale import hero
        return hero(state,t,events,original)
    return original(state,t,events,proof)
path.camera=call
if os.getenv('PICKUP'):
    sys.path.insert(0,str(H/'trucks'))
    import pickup
    pickup.install(fleet)
runpy.run_path(str(S/'stage/capture.py'),run_name='__main__')

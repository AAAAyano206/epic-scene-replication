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
    if os.getenv("PROOF")=="customs":
        from gate import build
        build()
    if os.getenv("PROOF")=="speed":
        from speed import build
        build()
    if os.getenv("PROOF")=="works":
        from works import install
        install()
    if os.getenv("PROOF")=="freight":
        from freight import set_dress
        set_dress()
    if os.getenv("PROOF") in ("quay","patrol"):
        from quay import yard
        yard()
    if os.getenv("PROOF")=="unit":
        from unit import setup
        setup()
kerb.dress=finish
if os.getenv('DRY_WAKE'):
    from stage import effects
    _write=effects.Batch.write
    def dry(self,buf):
        return _write(self,[] if self.mesh.name.startswith("Road mist") else buf)
    effects.Batch.write=dry
dolly=runpy.run_path(str(H/'atlas/new-camera.py'))['harbor_dolly']
original=path.camera
def call(state,t,events,proof=False):
    if os.getenv('ANGLE') in ('turn','chase','market','bleed'):
        import turntable
        return getattr(turntable,os.getenv('ANGLE'))(state,t,events)
    if proof=='dock':
        from dock import camera
        return camera(state,t,events)
    if proof=='customs':
        from gate import shot
        return shot(state,t,events)
    if proof=='speed':
        from speed import shot
        return shot(state,t,events)
    if proof=='works':
        from works import camera
        return camera(state,t,events)
    if proof=='freight':
        from freight import shot
        return shot(state,t,events)
    if proof=='patrol':
        from patrol import camera
        return camera(state,t,events)
    if proof=='quay':
        from quay import shot
        return shot(state,t,events)
    if proof=='dolly':return dolly(state,t)
    if proof=='unit':
        from unit import unit
        return unit(state,t,events)
    if proof=='pursuit':
        from pursuit import pursuit
        return pursuit(state,t,events)
    if proof=='hero':
        from importlib import import_module
        hero=import_module(__import__('os').environ.get('CRANE','finale')).hero
        return hero(state,t,events,original)
    return original(state,t,events,proof)
path.camera=call
if os.getenv('PROOF')=='dock':
    import dock
    dock.install()
if os.getenv('PICKUP'):
    sys.path.insert(0,str(H/'trucks'))
    import pickup
    pickup.install(fleet)
if os.getenv('ANGLE')=='wire':
    from stage import load
    import wire
    wire.install(load)
runpy.run_path(str(S/'stage/capture.py'),run_name='__main__')

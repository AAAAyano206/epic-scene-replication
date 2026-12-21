"""Measured sky, rough building finishes and consistent specular response."""
import bpy,os,math,importlib.util
from pathlib import Path
base=Path(os.environ['FORGE'])
project=Path(__file__).resolve().parents[1]
root=project.parent/'2026-12-18-forge'
def module(file):
    spec=importlib.util.spec_from_file_location('forge_'+file.stem,file)
    pack=importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name]=pack
    spec.loader.exec_module(pack)
    return pack
def dress(s,cars,vault,state,frames,track):
    env=next(node for node in s.world.node_tree.nodes if node.type=='TEX_ENVIRONMENT')
    old=env.image
    env.image=bpy.data.images.load(str(base/'light/urban.hdr'),check_existing=True)
    nodes=s.world.node_tree.nodes
    tex=nodes.new('ShaderNodeTexCoord')
    rot=nodes.new('ShaderNodeMapping');rot.inputs['Rotation'].default_value[2]=1.39
    s.world.node_tree.links.new(tex.outputs['Generated'],rot.inputs[0])
    s.world.node_tree.links.new(rot.outputs[0],env.inputs[0])
    fac=float(os.getenv('CLOUD','.53'))
    if fac>0:
        fill=nodes.new('ShaderNodeTexEnvironment');fill.image=old
        mix=nodes.new('ShaderNodeMixRGB')
        mix.inputs[0].default_value=fac
        bg=nodes.get('Background')
        s.world.node_tree.links.new(env.outputs[0],mix.inputs[1])
        s.world.node_tree.links.new(fill.outputs[0],mix.inputs[2])
        s.world.node_tree.links.new(mix.outputs[0],bg.inputs[0])
        bg.inputs[1].default_value=1.095
        s.view_settings.exposure=.79
    for l in bpy.data.lights:
        if l.type=='SUN':
            l.angle=.137
            l.color=(1,.923,.84)
    s.camera.data.dof.aperture_fstop=3.65
    for item in bpy.data.objects:
        if item.name.startswith('Reflection strip'):item.hide_render=True
    for m in bpy.data.materials:
        if not m.use_nodes:continue
        p=m.node_tree.nodes.get('Principled BSDF')
        if p is None:continue
        if m.name.startswith('Port / '):
            p.inputs['Metallic'].default_value=.09
            p.inputs['Coat Weight'].default_value=.26
            p.inputs['Coat Roughness'].default_value=.22
            p.inputs['Emission Strength'].default_value*=.62
    print('FORGE LIGHTING',len(cars),flush=True)
    if os.getenv('BARE')!='1':
        import sys
        sys.path.append(str(root/'vehicles'))
        module(root/'vehicles/vehicles.py').dress(cars,vault,s,state,frames,track)
        print('FORGE VEHICLES',len(bpy.data.objects),flush=True)
def bind(body,cars,state,names):
    if os.getenv('BARE')=='1':return body
    import sys
    sys.path[:0]=[str(project/'body'),str(root/'material')]
    baseline=os.getenv('BASELINE')=='1'
    sub=module(root/'material/blender_driver.py' if baseline else project/'body/coachwork.py')
    path=root/'solve/strain.npz' if baseline else project/'solve/strain.npz'
    if not baseline:
        import glazing
        global settle
        settle=glazing.install(body,cars,path)
    obj=sub.wrap(body,cars,state,names,path)
    print('FOUNDRY COUPLED',not baseline,flush=True)
    count=[len(x) for x in obj.material.bindings]
    print('FORGE BIND',count,flush=True)
    assert min(count)>0
    return obj

def settle(index):
    pass

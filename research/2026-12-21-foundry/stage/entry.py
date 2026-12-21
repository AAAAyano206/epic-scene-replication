import os,sys
from pathlib import Path
import bpy
s=Path(os.environ['SLIP'])
g=Path(__file__).resolve().parent
sys.path[:0]=[str(g),str(g.parents[1]/'2026-12-18-grit/stage'),str(g.parents[1]/'2026-12-18-grit/truck'),str(s/'stage'),str(s/'mechanics')]
h=Path(os.environ['HARBOR'])
p=Path(os.environ['ROOTPACK'])/'stage/capture.py'
def run(code,fn):
    scope={'__file__':str(fn),'__name__':'__main__'}
    exec(compile(code,str(fn),'exec'),scope)
def capture():
    src=p.read_text()
    if os.getenv('BASELINE')!='1':
        src=src.replace("state=data['state'];tension", "state=np.load(os.environ['NEW_STATE'])['state'];tension")
    if os.environ.get('LOCAL_GPU'):
        src=src.replace("'OPTIX'","'METAL'").replace('configure(s)\n','configure(s)\n    s.render.threads_mode="FIXED";s.render.threads=3\n')

    if os.getenv('LOADS'):
        src=src.replace('    at(frames,state,objects,cars,cam,impacts,useproof)','    import driver\n    driver.install(cars,rigs,state,frames,track)\n    at(frames,state,objects,cars,cam,impacts,useproof)').replace('        rigs.update(a,tension[index])','        rigs.update(a,tension[index])\n        bpy.context.view_layer.update()\n        driver.apply(index,cars,rigs)')
        assert src.count('        driver.apply(index,cars,rigs)')==1
        src=src.replace('        driver.apply(index,cars,rigs)','        driver.apply(index,cars,rigs)\n        import leadfloor\n        leadfloor.apply(index,a,rigs)\n        lightset.settle(index)')
    if os.getenv('DRESS'):
        src=src.replace('    kerb.dress()','    kerb.dress()\n    import finishset\n    finishset.dress(cars,vault,s,state,frames,track)\n    import surface\n    surface.dress(cars,vault,s,state,frames,track)\n    import curb\n    curb.install()').replace('        if fx:fx.update(index)','        if fx:fx.update(index)\n        finishset.move(index)')
    if os.getenv('STAMPED'):
        src=src.replace('    dents=[]','    import bonnet\n    bonnet.fit(body)\n    dents=[]').replace('        chassis.apply(cars,lights,a,index)','        bonnet.step(index)\n        chassis.apply(cars,lights,a,index)')
    src=src.replace("    curb.install()","    curb.install()\n    import lightset\n    lightset.dress(s,cars,vault,state,frames,track)")
    src=src.replace("    bonnet.fit(body)","    bonnet.fit(body)\n    import lightset\n    body=lightset.bind(body,cars,state,data['names'])")
    import aftermath
    run(aftermath.attach(src),p)
import builtins
builtins.slip_capture=capture
fn=h/'production/run.py'
run(fn.read_text().replace("runpy.run_path(str(S/'stage/capture.py'),run_name='__main__')","slip_capture()"),fn)

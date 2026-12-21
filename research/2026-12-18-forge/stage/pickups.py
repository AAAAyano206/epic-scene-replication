"""Rephotograph the tracking truck and tire close-ups using their original Harbor clock."""
from pathlib import Path
import sys,os,bpy
g=Path(__file__).resolve().parent
base=g.parents[1]/'2026-12-18-grit'
sys.path[:0]=[str(g),str(base/'truck'),str(base/'stage'),str(Path(os.environ['SLIP'])/'stage')]
h=Path(os.environ['HARBOR'])
p=Path(os.environ['ROOTPACK'])/'stage/capture.py'
def run(code,fn):
    exec(compile(code,str(fn),'exec'),{'__file__':str(fn),'__name__':'__main__'})
def capture():
    src=p.read_text()
    step='    kerb.dress()'
    assert src.count(step)==1
    src=src.replace(step,step+"""
    import finishset, surface, lightset
    finishset.finishes()
    for car in (cars[0],cars[1]):finishset.nose(car)
    surface.dress(cars,vault,s,state,frames,track)
    lightset.dress(s,cars,vault,state,frames,track)
""")
    run(src,p)
import builtins
builtins.forge_capture=capture
fn=h/'production/run.py'
run(fn.read_text().replace("runpy.run_path(str(S/'stage/capture.py'),run_name='__main__')","forge_capture()"),fn)

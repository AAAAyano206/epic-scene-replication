"""Append one optics study to the earlier static P1 scene in a private staging copy."""
import os,sys
from pathlib import Path
root33=Path(__file__).resolve().parent
sys.path.insert(0,str(root33))
batch33=os.environ.get('OPTICS_GROUP','r33')
group33={'r36c':'r36b','r36d':'r36b','r36e':'r36b','r36f':'r36b','r36g':'r36b','r36h':'r36b','r36i':'r36b','r36j':'r36b','r35b':'clear','initial':'r35','repeat':'audit'}.get(batch33,batch33)
os.environ['PRISM_GROUP']='section-fit'
s17=(root33/'rig17.py').read_text()
def inject33(src):
    if group33 in ('r35','low','check','cabin','r36','r36b','hold','loadtest','clear'):
        token="drop11=.5*(fd11+rd11)"
        if src.count(token)!=1:raise RuntimeError("load hook")
        src=src.replace(token,"""from wheelstate import solve
    front33=solve(.340,.245,state11['front_single_wheel_load_N'],params11['front_kpa'])
    rear33=solve(.357,.305,state11['rear_single_wheel_load_N'],params11['rear_kpa'])
    fd11,rd11=front33['deflection'],rear33['deflection']
    (dest/'load33.json').write_text(json.dumps(dict(front=front33,rear=rear33),indent=1))
    drop11=.5*(fd11+rd11)""")
    hook="exec(compile(base,str(up),'exec'))"+chr(10)
    return src.replace(hook,"base=integrate(base)"+chr(10)+hook)
s17=s17.replace("exec(compile(source17,","source17=inject33(source17)"+chr(10)+"exec(compile(source17,")
def integrate(s):
 def change(a,b):
  nonlocal s
  if s.count(a)!=1:raise RuntimeError('upstream mismatch '+a)
  s=s.replace(a,b)
 change('for i in map(int,a.views):',"""exec(compile((root33/'stage.py').read_text(),'stage.py','exec'))
for i in map(int,a.views):""")
 change('    sc.frame_set(i);',"""    configure33(i)
    sc.frame_set(i);""")
 change('meta=dict(view=i,','meta=dict(stage=batch33,view=i,')
 return s
exec(compile(s17,str(root33/'rig17.py'),'exec'))

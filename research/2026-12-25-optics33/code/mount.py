"""Append one optics study to the earlier static P1 scene in a private staging copy."""
import os,sys
from pathlib import Path
root33=Path(__file__).resolve().parent
sys.path.insert(0,str(root33))
group33=os.environ.get('OPTICS_GROUP','r33')
os.environ['PRISM_GROUP']='section-fit'
s17=(root33/'rig17.py').read_text()
s17=s17.replace('exec(compile(source17,',"""source17=source17.replace("exec(compile(base,str(up),'exec'))\\n", "exec(compile(base,str(up),'exec'))\\n")
source17=source17.replace("exec(compile(base,str(up),'exec'))"+chr(10), "base=integrate(base)"+chr(10)+"exec(compile(base,str(up),'exec'))"+chr(10))
exec(compile(source17,""")
def integrate(s):
 def change(a,b):
  nonlocal s
  if s.count(a)!=1:raise RuntimeError('upstream mismatch '+a)
  s=s.replace(a,b)
 change('for i in map(int,a.views):',"""exec(compile((root33/'stage.py').read_text(),'stage.py','exec'))
for i in map(int,a.views):""")
 change('    sc.frame_set(i);',"""    configure33(i)
    sc.frame_set(i);""")
 change('meta=dict(view=i,','meta=dict(stage=group33,view=i,')
 return s
exec(compile(s17,str(root33/'rig17.py'),'exec'))

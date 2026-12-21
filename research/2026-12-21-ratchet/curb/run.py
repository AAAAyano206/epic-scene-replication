"""Render a separate one-way yielding curb hypothesis. Preserve the model inputs."""
from pathlib import Path
import sys,numpy as np
here=Path(__file__).resolve().parent
strict="--rigid" in sys.argv
sys.path.insert(0,str(here.parent/'lock'))
import render
render.PUBLIC=here.parent/"rigid" if strict else here
render.OUT_120=render.PUBLIC/'locked-120.mp4'
render.OUT_24=render.PUBLIC/'locked.mp4'
def project():
 from prepare_shader import build
 path=build(render.SOURCE_STAGE,render.RUNTIME.parent/('rigid-view' if strict else 'curb-view'))
 src=path.read_text()
 if strict:
  key='if(lockedLeftSheet)sillShift=0.;'
  assert src.count(key)==1
  src=src.replace(key,'''if(lockedLeftSheet){
    // The hinge branch below reads response.w even when the sill is disabled.
    // Kill every post-separation path on the selected sheet, including normal drift.
    response=vec4(0.);railDrop=0.;pillarShort=0.;sillShift=0.;yielded=0.;
   }''')
 key=' w=ori*p+centre;'
 assert src.count(key)==1
 table=np.loadtxt(here/'slip.csv',skiprows=1,delimiter=',')
 patch=[]
 for j,(a,b) in enumerate([(6,9.2),(9.2,12.4),(12.4,13.5)]):
  lines=[]
  for i in np.where(np.diff(table[:,j])>0.)[0]+1:
   lines.append(f'if(sampleId>={i}) displacement={table[i,j]:.8f};')
  if lines:patch.append(f"if(w.y>{a:.3f} && w.y<{b:.3f}){{"+'\n'.join(lines)+'}')
 shader=key+"""
 if(type==4 && mat==26 && w.x>5.6 && w.x<6.01 && w.z<.3){
    int sampleId=int(floor(time*120.+.5));
    float displacement=0.;
 """+'\n'.join(patch)+"""
    w.x+=displacement;
 }"""
 path.write_text(src.replace(key,shader))
 return path.parents[1]
render.prepare_project_view=project
render.render()

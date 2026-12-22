"""Original G12/15 tests on a new set. Never autoroute to long form."""
import sys,json,hashlib
from pathlib import Path
D=Path(__file__).resolve().parent
F=D.parent/'2026-12-22-foundry'
sys.path[:0]=[str(F/'g12'),str(F/'judge')]
from observe import pair
from compare import compare
def read(p):return json.loads(p.read_text())
def run():
 e=D/'evidence';out=D/'outputs'
 parent=F/'g15/outputs/base15.mp4'
 prev='plain'
 noise=pair([parent,out/'plain.mp4'])
 result={'repeat':noise,'permit_expansion':False}
 threshold={k:1.25*max(noise[k],.0001) for k in ['panel','roof']}
 result['threshold']=threshold
 for n in ['plain','flat','depth','shell']:
  before=read(e/'plain-diagnosis.json');a=read(e/(n+'-diagnosis.json'))
  surf=read(e/(n+'-surface.json'))
  cmp=compare(before,a)
  pixels=pair([out/(prev+'.mp4'),out/(n+'.mp4')])
  clock=pixels['clock'][1]
  checks={'improvement_vs_a':cmp['candidate_for_visual_review'],'visible_stable':surf['decision']=='no_growth_detected',
      'no_stall':clock['still']==0,'motion':clock['abrupt']<=1,
      'signal':all(pixels[k]>threshold[k] for k in threshold)}
  result[n]={'checks':checks,'old_surface':surf['decision'],'decision':'review' if all(checks.values()) else 'reject',
    'vs_a':cmp,'previous':prev,'signal':pixels}
  print(n,result[n]['decision'],checks,clock,round(pixels['panel'],2),round(pixels['roof'],2))
  prev=n
 (e/'gate.json').write_text(json.dumps(result,indent=1)+'\n')
if __name__=='__main__':run()

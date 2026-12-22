import sys,json,hashlib
from pathlib import Path
import numpy as np
d=Path(__file__).resolve().parent; w=Path(sys.argv[1]);e=d/'evidence'
sys.path.insert(0,str(d))
from motion import field,score
out={};a=field(w,'plain-in')
prev='plain'
for n in ['flat','depth','shell']:
 z=json.loads((e/(n+'.json')).read_text())
 b=field(w,n+'-in')
 out[n]={'previous':prev,'input_rgb_sha256':z['result'],'regions':{}}
 for k,window in [('pillar',[31,38,647,217,222,125]),('contact',[39,55,360,382,478,146]),('street',[31,95,1012,156,272,382])]:
  g=score(a,b,window);print(n,k,g['median_p50_p90']);out[n]['regions'][k]=g
 prev=n;a=b
(e/'input-flow-delta.json').write_text(json.dumps(out,indent=1)+'\n')

"""Paired exterior plates at common screen resolution, manually tagged once by viewpoint.
Also preserve the full comparison including interior dialogue, props, and the static hearing."""
from pathlib import Path
import numpy as np
import csv,json,collections
base=Path(__file__).resolve().parent
inside=set('13-pilot 15-bside 24-visor 32-listen 34-rack 37-tubepilot 83-drive 84-yellowin blue gray-flat mirror red-flat wave yellow-across yellow-flat'.split())
def get(edl,f):
    labels=json.loads(edl.read_text())
    vals=collections.defaultdict(list)
    for row in csv.DictReader(f.open()):
        i=int(row['shot'])-1
        take=labels[i]['take']
        if int(row['frame'])>=251*24 or take in inside:continue
        vals[take].append(float(row['p85_px']))
    return vals
old=get(base.parent/'2026-12-15-cockpit/approved.json',base/'logs/iii-flow.csv')
new=get(base/'edit.json',base/'logs/iv-flow.csv')
shared=sorted(set(old)&set(new))
a=np.array([[np.median(v[n]) for n in shared] for v in [old,new]])
write=dict(window_s=[54,251],metric='p85 per adjacent sampled pair, then median per take, equal weight across matched exterior takes only',matched_exterior=len(shared),exclusions=sorted(inside),old_median=np.median(a[0]),new_median=np.median(a[1]),higher=int((a[1]>a[0]).sum()),lower=int((a[1]<a[0]).sum()),pairs=[dict(plate=n,old=round(x,3),new=round(y,3)) for n,x,y in zip(shared,*a)])
(base/'logs/exteriors.json').write_text(json.dumps(write,ensure_ascii=False,indent=2)+'\n')
print(len(shared),write['old_median'],write['new_median'],write['higher'],write['lower'])

"""Apply the existing 4.6 m/s² brake model on approach to the closing gates."""
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);assert (p/'HARBOR-SCRATCH').is_file()
file=p/'research/2026-12-17-switchyard/evidence/traffic.json'
rows=json.loads(file.read_text())
for c in rows:
    if c['road']==170 and c['axis']==1:
        d=c['direction'];v=c['v']
        x=342.5 if d<0 else 322.
        # Extend the free-running segment to its tangent with the brake curve.
        old=c['t']-(v/9.2 if c['stop'] else 0)
        c['t']=old+(x-c['origin'])/(v*d)+v/9.2
        c['origin']=x;c['stop']=True
file.write_text(json.dumps(rows,indent=1)+'\n')

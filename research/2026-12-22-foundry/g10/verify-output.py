"""Reapply the identical input-clock measurements to released outputs. Not an acceptance gate."""
import runpy
from pathlib import Path
import numpy as np,json
root=Path(__file__).resolve().parent
a=runpy.run_path(str(root/'audit-guide.py'))
t=np.genfromtxt(root/'programs/phase.csv',delimiter=',',names=True)['light_guide_index']
summary={}
for stem,clk,guide in [('ref8',a['old'],'held'),('motion',t,'motion')]:
    ref=json.loads((root/'evidence'/(guide+'-clock.json')).read_text())
    val=a['stats'](root/'outputs'/(stem+'.mp4'),clk)
    a['asjson'](root/'evidence'/(stem+'-generated.json'),val)
    for name,r in [(guide+'_guide',ref),(stem+'_output',val)]:
        summary[name]=dict(sha=r['sha'],near_repeat=r['near_repeat_count'],p95=r['differences_p95'],
                        landing=r['landing']['relative'],late=r['end']['relative'],
                        large_steps=r['heavy_stutter_count'],last=r['rows'][-1]['mae'])
        print(name,summary[name])
a['asjson'](root/'evidence/transfer.json',summary)

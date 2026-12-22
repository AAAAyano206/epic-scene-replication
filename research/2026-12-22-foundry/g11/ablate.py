"""Check that actual feedback, literature signal, and coverage determine the compiled source."""
import json,copy,runpy,hashlib
from pathlib import Path
D=Path(__file__).resolve().parents[1]
A=D/'g11'
op=runpy.run_path(str(A/'compile-contact.py'))
def read(p):return json.loads(p.read_text())
def run():
    e=[read(D/g/'evidence'/(n+'-diagnosis.json')) for g,n in [('g8','anchor'),('g9','learned'),('g10','motion')]]
    docs=read(A/'programs/sources.json')
    alt=copy.deepcopy(e)
    for v in alt:
        for item in v['ranked_problems']:
            if item['code']=='roof_contact_readability':item['metrics']['coverage']=1.
    report={}
    for k,data,literature in [('actual',e,docs),('perfect_tracking',alt,docs),('no_source',e,dict(technical_reading=[]))]:
        source,recipe=op['formula'](data,literature)
        report[k]=dict(program=hashlib.sha256(source.encode()).hexdigest(),**recipe)
    assert len(set(x['program'] for x in report.values()))==3
    assert report['actual']['program']==op['sha'](A/'programs/evolve.py')
    assert not read(A/'programs/contact.json')['trial']
    op['save'](A/'evidence/ablation.json',report)
if __name__=='__main__':run()

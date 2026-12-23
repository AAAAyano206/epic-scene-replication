"""Use frozen G33 metrics. Keep seed assignment and thresholds unchanged."""
from pathlib import Path
import sys, json,hashlib,os
D=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'g33-parent/programs'))
from score import evaluate,verdict,F,read,write
G=D/'g41-bridge'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run(name):
    if name=='parent':
        audit=[]
        for i in range(6):
            p=f'parent-{i}'
            a,b=[D/folder for folder in ('g33-parent','g41-bridge')]
            def events(f):
                return [json.loads(line)['digest'] for line in (f/'evidence'/(p+'.ndjson')).read_text().splitlines() if '"parent"' in line and '"digest"' in line]
            raw=[sha(x/'takes'/(p+'.mp4'))for x in (a,b)]
            audit.append(dict(index=i,original=raw[0],current=raw[1],byte_equal=raw[0]==raw[1],
                  states_equal=events(a)==events(b) and len(events(a))==14))
        write(G/'evidence/parent/repeat.json',audit)
        assert all(x['byte_equal'] and x['states_equal']for x in audit),audit
        print('6 parents, 84 paired states confirmed')
        return
    F[name]='g41-bridge' if name=='bridge' else 'g42-evolve'
    e=D/F[name]/'evidence'
    if name!='bridge':(e/'motion.json').write_bytes((e/name/'motion.json').read_bytes())
    evaluate(name);verdict(name)
    if name!='bridge':
        for k in ('gate','motion','scores'):(e/(k+'.json')).replace(e/name/(k+'.json'))
if __name__=='__main__':run(sys.argv[1])

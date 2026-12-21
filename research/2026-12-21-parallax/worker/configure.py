from pathlib import Path
import sys,json,re
g=int(sys.argv[1]);name=sys.argv[2]
assert re.fullmatch('[a-z]+[1-5]',name)
n=int(name[-1])
spec=json.loads(Path('prompts/segments.json').read_text())[n-1]
spec.update(name=name,device=g)
if name.startswith('lock'):spec.update(anchor=.8)
if name.startswith('film'):spec.update(anchor=.12)
Path(f'clips/{g}.json').write_text(json.dumps(spec)+'\n')
for key,val in dict(n=n,steps=spec['steps'],shiftval=spec['shift'],seed=spec['seed']).items():
 print(key+'='+str(float(val) if key=='shiftval' else int(val)))

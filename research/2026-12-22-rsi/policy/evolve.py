"""Generate a bounded choice function from *prior* measured errors, not judge scores on the target."""
from pathlib import Path
import hashlib,json,sys,ast,statistics,subprocess as sp
D=Path(__file__).resolve().parents[1]
choices=['held','rear','load','damage']
dims=['rear','landing','slide']
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rsi_features(r,n):
 p=D/r/'evidence'
 probe=json.loads((p/(n+'-probe.json')).read_text())
 settings=json.loads((p/(n+'-settings.json')).read_text())
 qc=json.loads((p/(n+'.json')).read_text())
 assert qc['media']['sha256']==probe['sha256']
 def risk(k):
  t=probe['tracks'][k]
  # Force any broken track above the maximum clipped residual band.
  if t['px'] is None:return 1+1-t['samples']/t['expected']
  return min(1.,t['px']/(18 if k in ('rear','landing') else 3))
 # This only proposes another experiment. Brightness is deliberately excluded.
 v=[risk('rear'),risk('landing'),(risk('slide')+risk('plate'))/2]
 if qc['hard_failures']:v=[x+2 for x in v]
 mode=settings['clip'].split('.')[0]
 if r!='g1':mode=json.loads((D/r/'choices.json').read_text())[n]['mode']
 return dict(run=r+'/'+n,mode=mode,features=[round(x,6) for x in v],hash=probe['sha256'])
def score(rows,weight):
 result={}
 for mode in choices:
  a=[r['features'] for r in rows if r['mode']==mode]
  if not a:continue
  med=[statistics.median(x[i] for x in a) for i in range(3)]
  worst=[max(x[i] for x in a) for i in range(3)]
  result[mode]=round(sum(w*(.75*m+.25*z) for w,m,z in zip(weight,med,worst)),6)
 return result
def propose(stage):
 rows=[rsi_features('g1',k) for k in ['ref','a','b','c']]
 if stage!='screen':
  count=json.loads((D/"g1"/"repeat.json").read_text())["pairs"] if (D/"g1"/"repeat.json").is_file() else 3
  assert count in (2,3)
  for i in range(count):
   for label in ['p','s']:rows.append(rsi_features('g1',label+str(i)))
 parent=None
 if stage=='g3':
  parent=D/'g2'/'child.py'
  assert digest(parent)==json.loads((D/'g2'/'search.json').read_text())['code_sha256']
  runs=json.loads((D/'g2'/'choices.json').read_text())
  rows.extend(rsi_features('g2',k) for k in runs)
 dest=D/('g1' if stage=='screen' else stage);dest.mkdir(exist_ok=True)
 # Generate alternative policy orderings. A one-sided search never touches the acceptance function.
 if stage=='screen':
  screen=score(rows,[1,1,1]);order=sorted(choices[1:],key=lambda c:screen[c])
  dump(dest/'screen.json',dict(rows=rows,score=screen,candidate=order[0]))
  return print(order[0])
 weights=[1.]*3
 if parent:
  weights=json.loads((D/'g2'/'search.json').read_text())['weights']
  last=[x for x in rows if x['run'].startswith('g2/')]
 else:last=rows
 rates=[statistics.mean(r['features'][i] for r in last) for i in range(3)]
 # Boost failures that remain hard after current policy. Cap growth. Refuse arbitrary code input.
 weights=[round(min(4.,w*(1+v/2)),5) for w,v in zip(weights,rates)]
 scores=score(rows,weights)
 order=sorted(choices,key=lambda c:scores[c])
 program='def choose(available):\n'
 for name in order:program+=f"    if {name!r} in available:\n        return {name!r}\n"
 program+='    return None\n'
 tree=ast.parse(program)
 allowed=(ast.Module,ast.FunctionDef,ast.arguments,ast.arg,ast.If,ast.Compare,ast.Constant,ast.In,ast.Name,ast.Load,ast.Return)
 assert all(isinstance(node,allowed) for node in ast.walk(tree))
 assert all(isinstance(x, str) and x in choices for x in order)
 child=dest/'child.py'
 child.write_text(program)
 base=dest/'parent.py'
 if stage=='g2':base.write_text("def choose(available):\n    if 'load' in available:\n        return 'load'\n    return 'held'\n")
 else:base.write_bytes(parent.read_bytes())
 diff=sp.run(['diff','-u','--label','parent.py','--label','child.py',str(base),str(child)],capture_output=True,text=True)
 assert diff.returncode in [0,1]
 (dest/'policy-change.txt').write_text(diff.stdout or 'No code change.\n')
 # Execute exactly the code that is archived. Parent is the registered fixed baseline or previously generated code.
 def evaluate(path):
  env={'__builtins__':{}};exec(compile(path.read_text(),path.name,'exec'),env)
  return env['choose'](choices)
 pick={'p':evaluate(base),'s':evaluate(child)}
 jobs={}
 for i in range(2):
  task=json.loads((dest/'inputs'/(stage+str(i))/'task.json').read_text())
  for arm in ['p','s']:
   name=stage+str(i)+arm
   jobs[name]=dict(task=stage+str(i),arm=arm,mode=pick[arm],seed=task['seed'],gpu=(5 if (arm=='p')==(i==0) else 6))
 dump(dest/'choices.json',jobs)
 dump(dest/'search.json',dict(rows=rows,weights=weights,errors=rates,scores=scores,ranking=order,selected=pick,parent_sha256=digest(base),code_sha256=digest(child),same_action=pick['p']==pick['s']))
 print(pick)
if __name__=='__main__':propose(sys.argv[1])

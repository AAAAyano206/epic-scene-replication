"""Separate matched diagnostic. Remove the shared failed first choice, leave both archived programs unchanged."""
from pathlib import Path
import json,sys,shutil,hashlib
from evolve import D,choices,dump,digest
def build(stage):
 src=D/stage;dst=D/(stage+'x');dst.mkdir(exist_ok=True)
 frozen=src/'before-third-pair' if stage=='g2' else src
 rec=json.loads((frozen/'search.json').read_text())
 jobs=json.loads((src/'choices.json').read_text())
 assert rec['same_action'] and len(jobs)==4
 failed=rec['selected']['p']; moves=[k for k in choices if k!=failed]
 picks={}
 for label,file in [('p','parent.py'),('s','child.py')]:
  f=frozen/file
  assert digest(f)==rec['parent_sha256' if label=='p' else 'code_sha256']
  scope={'__builtins__':{}};exec(compile(f.read_text(),f.name,'exec'),scope)
  assert scope['choose'](choices)==failed
  picks[label]=scope['choose'](moves)
  assert picks[label] in moves
 updated={}
 for label,file in [('p','parent.py'),('s','child.py')]:
  scope={'__builtins__':{}};exec(compile((src/file).read_text(),file,'exec'),scope)
  updated[label]=scope['choose'](moves)
 dump(dst/'ablation.json',dict(snapshot='first locked before third seed',refit_choices=updated,removed=failed,available=moves,selected=picks,same_action=picks['p']==picks['s'],purpose='diagnostic only; barred from promotion'))
 print(picks)
 new={}
 for n,row in jobs.items():
  target=dst/'inputs'/row['task'];target.mkdir(parents=True,exist_ok=True)
  for v in ['guide.mp4','task.json']:shutil.copyfile(src/'inputs'/row['task']/v,target/v)
  new['x'+n[1:]]=dict(row,mode=picks[row['arm']])
 dump(dst/'choices.json',new)
if __name__=='__main__':build(sys.argv[1])

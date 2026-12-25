import json
from pathlib import Path
from gate import evaluate
def audit(items):
 result={}
 for name,rows in items.items():
  rec={k:dict(status=v[0],evidence=v[1])for k,v in rows.items()}
  result[name]={'observations':rec,'check':evaluate(rec)}
 return result
if __name__=='__main__':
 p=Path(__file__).resolve().parents[1]/'log'
 rows=json.loads((p/'observations.json').read_text())
 (p/'gate.json').write_text(json.dumps(audit(rows),ensure_ascii=False,indent=1)+'\n')

from sequence import *
from picture import sha,E
import re
def main():
 plan=rows();speech=cues()
 for c in speech:
  p=PREV/'radio/audio'/(c['id']+'.wav')
  assert sha(p)==json.loads(p.with_suffix('.json').read_text())['sha256']
 with (D/'timeline.md').open('w')as f:
  print('# 放行 · 场面和声音\n\n正片时间单位为秒，剪辑出点不含。原片依据来自[导演拆解](../2026-12-18-vault-study/script.md)，参考号是对应动作的镜号或场号。前哨的查车冲突和把空库当诱饵是改编。\n',file=f)
  print('| 时间 | 镜头 | 这一镜发生了什么 | 从这一镜开始的对讲 |\n|---|---|---|---|',file=f)
  for r in plan:
   k=r['key'];a=r['start'];b=r['last'];rel=path(r).relative_to(D.parent)
   url='../'+rel.as_posix()
   lines=' / '.join(f"{c['start']/24:.2f} {c['subtitle']}"for c in speech if a<=c['start']<b)
   print(f"| {a/24:.2f}–{b/24:.2f} | [{k}]({url}) | {r['desc']} | {lines} |",file=f)
 (E/'selection.json').write_text(json.dumps(dict(edit=plan,dialogue=speech),indent=1,ensure_ascii=False)+'\n')
if __name__=='__main__':main()

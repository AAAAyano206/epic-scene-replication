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
   k=r['key'];a=r['start'];b=r['last'];rel='.' if r['source']=='tandem' else '../'+sets[r['source']].name
   lines=' / '.join(f"{c['start']/24:.2f} {c['subtitle']}"for c in speech if a<=c['start']<b)
   print(f"| {a/24:.2f}–{b/24:.2f} | [{k}]({rel}/takes/{r['clip']}.mp4) | {r['desc']} | {lines} |",file=f)
 (E/'selection.json').write_text(json.dumps(dict(edit=plan,dialogue=speech),indent=1,ensure_ascii=False)+'\n')
 if (Q/'logs').exists():
  jobs=[]
  for clock in sorted((Q/'logs').glob('*.clock')):
   tag,kind=clock.stem.rsplit('-',1);start,end=map(int,clock.read_text().split())
   still,motion,request,anchor=(D/'prompts'/(tag+'.args')).read_text().split()
   jobs.append(dict(take=tag,type=kind,elapsed_s=end-start,seed=int(still if kind=='image' else motion),request_s=0 if kind=='image' else int(request),anchor=anchor,selected=any(r['source']=='tandem' and (r['clip']==tag if kind=='video' else (D/'prompts'/(r['clip']+'.args')).read_text().split()[-1]==tag) for r in plan)))
  if jobs:(E/'jobs.json').write_text(json.dumps(jobs,indent=1)+'\n')
  print(len(jobs),sum(j['elapsed_s']for j in jobs),sum(j['request_s']for j in jobs))
 print(len(plan),sum(r['last']-r['start'] for r in plan if r['source']=='tandem'),plan[-1]['last'],len(speech))
if __name__=='__main__':main()

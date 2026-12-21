"""Publish timing and provenance only, never client/server logs."""
from pathlib import Path
from conform import D,Q,E,sha,shots
import json,csv
def main():
 result=[];shots_used=shots();selected={s['clip']for s in shots_used}
 deck={row['take']:row for row in csv.DictReader((D/'edit/board.tsv').open(),delimiter='\t')}
 for key,base in [('forked','split'),('median','split'),('side','blast'),('span','horizon'),('swallow','pass'),('look','decide')]:
  deck[key]=deck[base]
 for path in sorted((Q/'logs').glob('*.clock')):
  name,kind=path.stem.rsplit('-',1)
  v=path.read_text().split();assert len(v)==2
  pic,seed,seconds,first=(D/'prompts'/f'{name}.args').read_text().split()
  item={'take':name,'type':kind,'elapsed_s':int(v[1])-int(v[0]),'seed':int(pic if kind=='image' else seed)}
  if kind=='video':
   item.update(request_s=int(seconds),anchor=first,used=name in selected,source_shot=int(deck[name]['source_shot']))
  result.append(item)
 bad=['decide','median']
 receipt={'successful':result,'interrupted_before_encoding_completed':bad,
  'still_count':sum(r['type']=='image'for r in result),'clip_count':sum(r['type']=='video'for r in result),
  'requested_video_seconds_completed':sum(r.get('request_s',0)for r in result),
  'total_request_wallclock_s':sum(r['elapsed_s']for r in result),
  'used_takes':len(selected),'edit_frames':sum(r['until']-r['start']for r in shots_used)}
 (E/'jobs.json').write_text(json.dumps(receipt,indent=1)+'\n')
 print({k:v for k,v in receipt.items()if k!='successful'})
 with (D/'timeline.md').open('w')as out:
  print('# 《双索·中间那条路》成片镜头表\n\n时间为秒，出点不含。参考镜号对应[原片拆解](../2026-12-18-vault-study/timeline.md)。镜头按新片顺序排列。\n',file=out)
  print('| 正片 | 参考镜号 | 参考时间码 | 新片动作 | 动态提示词与原始拍次 |\n|---|---|---|---|---|',file=out)
  for r in shots_used:
   k=r['clip'];d=deck[k]
   print(f"| {r['start']/24:.2f}–{r['until']/24:.2f} | {d['source_shot']} | {d['timecode']} | {r['description']} | [{k}](prompts/{k}.txt) · [素材](takes/{k}.mp4) |",file=out)
if __name__=='__main__':main()

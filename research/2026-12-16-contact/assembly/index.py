"""Publish a readable frame-accurate scenario with source ranges and sanitized take receipts."""
import csv,hashlib,json,os,subprocess as sp,sys
from pathlib import Path
from edition import guarded,timed,file as version,captions,programme
w=Path(__file__).resolve().parents[1];root=w.parents[1]
old=w.parent/'2026-12-16-structure'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def code(i):return f'{i//1440:02}:{i//24%60:02}:{i%24:02}'
def timeline():
 edit=json.loads((w/'assembly'/version('edit.json')).read_text())
 notes=json.loads((w/'assembly/shot-notes.json').read_text())
 sound=list(csv.DictReader(captions.open(),delimiter='\t'))
 out=['# 《第二轨》'+('10.2' if guarded else '10.1' if timed else '10')+' 版放映台本','','时码取分、秒和帧，每秒 24 帧，出点和源区间末端不含在内。对白归在它开口的镜头。★ 表示旧素材存在时长映射。本轮五处替换均为一源帧对应一格。画面一栏写剪辑意图，实际通过情况见[审片结论](README.md)。','','| 镜号 | 入点–出点 | 帧数 | 画面 | 对白 | 源片与帧区间 |','| ---: | --- | ---: | --- | --- | --- |']
 for i,row in enumerate(edit,1):
  a=row['at'];b=a+row['frames'];src=root/row['source']
  assert src.is_file()
  text=' / '.join(v['role']+'「'+v['text']+'」' for v in sound if a<=round(float(v['start'])*24)<b)
  tag=' ★' if row['count']!=row['frames'] else ''
  rev='，翻转' if row.get('flip') else ''
  beat=notes.get(str(i)) or row.get('beat')
  assert beat and beat!=row['take'], i
  out.append(f"| {i} | {code(a)}–{code(b)} | {b-a}{tag} | {beat} | {text} | [{row['take']}]({os.path.relpath(src,w)}) {row['first']}–{row['first']+row['count']}{rev} |")
 assert b==7200
 (w/version('timeline.md')).write_text('\n'.join(out)+'\n')
def inventory():
 d=w/'takes';items=[]
 tasks=['b04df89c-a24c-42af-8bd4-0e66d83f791f','c08511c1-5bed-4d76-881c-bd1c6f3b0151','c4856cce-0cc9-4959-a85f-a2400b267b6e']
 for tag in ('photos','end','v1','v2','v3'):
  lines=[s.split() for s in (d/(tag+'.events')).read_text().splitlines()]
  for a,b in zip(lines[::2],lines[1::2]):
   assert a[:2]==b[:2] and a[3]=='start'
   vid=tag.startswith('v')
   name=a[0];file=d/(name+('.mp4' if vid else '.png')); assert sha(file)==b[3]
   src=d/(name+('.txt' if vid else '-image.txt'))
   rec=dict(name=name,job=tasks[int(tag[1])-1] if vid else name+'-'+a[1],model='MiniMax-H3/fl2va' if vid else 'MiniMax-H3-Image',seed=int(a[1]),steps=4 if vid else 6,
       prompt=src.name,sha256=b[3],output=file.name,bytes=file.stat().st_size,elapsed_sec=int(b[2])-int(a[2]),size=[1344,768])
   if vid:
    n=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,nb_frames,r_frame_rate,duration','-of','json',file]))['streams'][0]
    assert n['r_frame_rate']=='24/1'
    rec.update(first=sha(d/(name+'.png')),last=sha(d/(name+'-end.png')) if (d/(name+'-end.png')).exists() else None,request_seconds=4 if tag=='v1' else 7,decoded_frames=int(n['nb_frames']),stream_s=float(n['duration']),accepted_frames=66 if tag=='v1' else 0,stream_probe=n)
   items.append(rec)
 assert len(items)==14
 (d/'jobs.json').write_text(json.dumps(items,indent=1)+'\n')
 print('seconds by type',sum(x['elapsed_sec']for x in items if 'decoded_frames' not in x),[x['elapsed_sec']for x in items if 'decoded_frames'in x])
if __name__=='__main__':timeline();inventory()

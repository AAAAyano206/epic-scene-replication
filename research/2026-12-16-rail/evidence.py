"""Rebuild per-shot evidence, no network. Source files are original project footage."""
from pathlib import Path
import csv,hashlib,json,subprocess as sp
import numpy as np
p=Path(__file__).resolve().parent;root=p.parents[1];o=p/'outputs';logs=p/'logs'
def read(file):return json.loads(file.read_text())
def sha(f):
 h=hashlib.sha256()
 with f.open('rb') as fp:
  for chunk in iter(lambda:fp.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
def tc(frame):
 m,r=divmod(frame,1440);s,f=divmod(r,24)
 return f'{m:02d}:{s:02d}:{f:02d}'
def video(file):
 r=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,width,height,codec_name,duration,nb_frames,r_frame_rate,sample_rate,channels','-of','json',file]))
 return dict(file=str(file.relative_to(p)),bytes=file.stat().st_size,sha256=sha(file),streams=r['streams'])
def measure():
 media={file.name:video(file) for file in sorted(o.glob('*.mp4'))}
 for k in ['revision-screen','revision','watch','rail','rail-screen','minute','revision-minute']:
  v,a=media[k+'.mp4']['streams'];duration=60 if k.endswith('minute') else 300
  assert v['codec_name']=='h264' and int(v['nb_frames'])==duration*24 and v['r_frame_rate']=='24/1'
  assert a['codec_name']=='aac' and int(a['channels'])==2 and abs(float(a['duration'])-duration)<.03
 r=read(p/'revision.json');shots=[]
 assert sum(t['frames'] for t in r)==7200
 for j,t in enumerate(r,1):
  a=t['at'];b=a+t['frames'];source=t['source']
  assert t['first']>=0 and t['first']+t['count']<=int(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames','-of','csv=p=0',root/source]))
  if t['kind']=='vii':assert t['count']==t['frames']
  shots.append(f"| {j} | {tc(a)}–{tc(b)} | [{t['take']}](../../{source}) | {t['first']}–{t['first']+t['count']-1} | {t['frames']} | {t.get('beat','沿用前版')} |")
 (p/'timeline.md').write_text('# 第二轨第七版复剪逐镜表\n\n按 24 帧每秒记时。片内时间含起点、不含终点。素材帧号从 0 起，首尾均包含。帧数为成片用量。\n\n| 镜 | 片内时码 | 素材 | 源帧 | 帧数 | 动作与剪接 |\n|---:|---|---|---|---:|---|\n'+'\n'.join(shots)+'\n')
 trials=[];lines=(logs/'events.txt').read_text().splitlines()
 assert len(lines)==74
 for a,b in zip(lines[::2],lines[1::2]):
  name,seed,start,act=a.split();nm,k,end,h=b.split();assert (name,seed)==(nm,k) and act=='start'
  kind='video' if int(seed)>16121000 else 'image'
  out=o/(name+('.mp4' if kind=='video' else '.png'));assert sha(out)==h
  prompt=name+('' if kind=='video' else '-image')+'.txt'
  path=next(x/prompt for x in (p/'director',p/'prompts') if (x/prompt).is_file())
  trials.append(dict(name=name,kind=kind,seed=int(seed),seconds=int(end)-int(start),sha256=h,prompt=str(path.relative_to(p)),source_frames_used=sum(t['frames'] for t in r if t['source']==str(out.relative_to(root))) if kind=='video' else None))
 assert len((logs/'jobs.txt').read_text().splitlines())==16
 q=read(o/'frames.json')
 stats={k:round(float(np.mean([v['psnr'][k] for v in q if 'psnr' in v])),3) for k in ('native','lanczos','dlss')}
 black=np.array([v['positions'][2][0] for v in q]);speed=-np.diff(black)*24
 assert np.allclose(speed[:29],11.04) and np.all(np.diff(speed[29:75])<0) and np.allclose(speed[75:],0)
 counts={}
 for filename,total in [('rail-ngx.log',144),('signal-result.log',36)]:
  st=(logs/filename).read_text().splitlines()
  assert len(st)==total and all(l.startswith(f'frame={i} ') and 'ngx=0x1 ' in l for i,l in enumerate(st));counts[filename]=len(st)
 info=dict(shots=len(r),delivered_frames=sum(t['frames']for t in r),ngxs=counts,psnr_dB=stats,reference_frames=[i for i,x in enumerate(q)if 'psnr' in x],black_brake=dict(start=29,hold=75,initial_m_s=round(float(speed[0]),4),monotonic=True),trials=trials,files=media)
 (logs/'evidence.json').write_text(json.dumps(info,indent=1,ensure_ascii=False)+'\n')
 print(len(media),len(r),stats,counts,len(info['reference_frames']))
if __name__=='__main__':measure()

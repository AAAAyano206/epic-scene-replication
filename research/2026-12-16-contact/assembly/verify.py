"""Check the final picture splice and the decoded feature, including both audio channels."""
from pathlib import Path
from edition import timed,file as version,captions,programme
import json,hashlib,subprocess as s
base=Path(__file__).resolve().parents[1]; d=base/'outputs'
def run(*v):
 return s.check_output(list(map(str,v))).decode()
def digest(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def packets(name):
 cmd=['ffmpeg','-nostdin','-v','error','-threads','1','-i',name]
 rows=run(*cmd,'-map','0:v','-c','copy','-f','framehash','-hash','sha256','-')
 v={}
 for row in rows.splitlines():
  if row.startswith('#'):continue
  _,dt,pts,n,size,h=row.split(',')
  assert int(pts) not in v
  v[int(pts)]=h.strip()
 assert len(v)==7200
 v=dict(enumerate(sorted(v.items())))
 return v,run(*cmd,'-map','0:a','-c','copy','-f','hash','-hash','sha256','-').strip()
a,u=packets(base.parent/'2026-12-16-structure/outputs/film.mp4'); b,v=packets(d/version('contact.mp4'))
delta=[k for k in range(7200) if a[k]!=b[k]]
print('video packet changes',len(delta),min(delta),max(delta),'identical audio',u==v,flush=True)
assert delta==list(range(4536,5032))+list(range(6307,6443)) and (u!=v if timed else u==v)
report={'master_changed_picture_pts_frames':delta,'reference_audio_stream':u,'output_audio_stream':v,'files':{}}
for name in ['contact','contact-screen','watch','action','half','compare']:
 p=d/version(name+'.mp4')
 info=json.loads(run('ffprobe','-v','error','-show_streams','-of','json',p))['streams']
 x=info[0]
 frames={'action':496,'half':992,'compare':496}.get(name,7200)
 assert x['r_frame_rate']=='24/1' and int(x['nb_frames'])==frames
 if frames==7200:
  assert abs(float(x['duration'])-300)<.001 and abs(float(info[1]['duration'])-300)<.05 and info[1]['channels']==2
 cmd=['ffmpeg','-nostdin','-xerror','-v','error','-threads','2','-filter_threads','1','-i',p,'-map','0:v:0','-map','0:a?','-progress','pipe:1','-nostats','-f','null','-']
 lines=run(*cmd).splitlines()
 assert lines[-1]=='progress=end'
 n=int([v.split('=')[1] for v in lines if v.startswith('frame=')][-1]);assert n==frames
 report['files'][version(name)]=dict(sha256=digest(p),bytes=p.stat().st_size,decoded=n,size=[x['width'],x['height']],video_s=x['duration'],audio_s=info[1]['duration'] if len(info)>1 else None)
 print(name,n,flush=True)
(base/'logs'/version('playback.json')).write_text(json.dumps(report,indent=1)+'\n')

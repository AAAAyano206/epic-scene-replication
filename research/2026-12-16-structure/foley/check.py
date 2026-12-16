"""Check the final picture splice and the decoded feature, including both audio channels."""
from pathlib import Path
import json,hashlib,subprocess as s
base=Path(__file__).resolve().parents[1]; d=base/'outputs'
def run(*v):
 return s.check_output(list(map(str,v))).decode()
def digest(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def packets(name):
 cmd=['ffmpeg','-nostdin','-v','error','-threads','1','-i',d/(name+'.mp4')]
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
report=dict(files={},picture={},common_audio=None)
source={'film':'quay','film-screen':'quay-screen','film-watch':'quay-watch','impact-sound':'collision'}
def stream(p,k):
 return run('ffmpeg','-nostdin','-v','error','-i',p,'-map','0:'+k+':0','-c','copy','-f','hash','-hash','sha256','-').strip()
for name,prior in source.items():
 p=d/(name+'.mp4');previous=d/(prior+'.mp4')
 if name!='impact-sound':
  a,old=packets(prior);b,aac=packets(name)
  assert a==b and aac!=old
  if report['common_audio'] is None:report['common_audio']=stream(base/'foley/program.m4a','a')
  assert aac==report['common_audio']
 assert stream(previous,'v')==stream(p,'v')
 report['picture'][name]=dict(identical_to=prior,sha256=stream(p,'v'))
 info=json.loads(run('ffprobe','-v','error','-show_streams','-of','json',p))['streams']
 x=info[0]
 frames={'impact-sound':272}.get(name,7200)
 assert x['r_frame_rate']=='24/1' and int(x['nb_frames'])==frames
 if frames==7200:
  assert abs(float(x['duration'])-300)<.001 and abs(float(info[1]['duration'])-300)<.05 and info[1]['channels']==2
 cmd=['ffmpeg','-nostdin','-xerror','-v','error','-threads','2','-filter_threads','1','-i',p,'-map','0:v:0','-map','0:a?','-progress','pipe:1','-nostats','-f','null','-']
 lines=run(*cmd).splitlines()
 assert lines[-1]=='progress=end'
 n=int([v.split('=')[1] for v in lines if v.startswith('frame=')][-1]);assert n==frames
 report['files'][name]=dict(sha256=digest(p),bytes=p.stat().st_size,decoded=n,size=[x['width'],x['height']],video_s=x['duration'],audio_s=info[1]['duration'] if len(info)>1 else None)
 print(name,n,flush=True)
(base/'logs/film-playback.json').write_text(json.dumps(report,indent=1)+'\n')

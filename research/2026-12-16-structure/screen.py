"""Decode the delivered feature, audit the action edit, and extract honest real-time and half-speed reviews."""
import cv2,json,numpy as np,subprocess as sp,sys,hashlib
from pathlib import Path
w=Path(__file__).resolve().parent;root=w.parents[1];d=w/'outputs';out=w/'shots';log=w/'logs'
cv2.setNumThreads(1)
def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def run(args):sp.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','2','-filter_threads','1','-filter_complex_threads','1','-nostdin','-y','-xerror']+list(map(str,args)),check=True)
edit=json.loads((w/'edit.json').read_text());ranges=json.loads((w/'focus.json').read_text())
assert sum(r['frames'] for r in edit)==7200 and edit[0]['at']==0
for r in edit:
 if r['kind']=='viii':assert r['count']==r['frames'] and not r['flip']
src=d/'structure.mp4'
marks={};result={};sample=[]
for name,(start,end) in ranges.items():
 rows=[r for r in edit if r['at']<end and r['at']+r['frames']>start]
 assert len(rows)==1,(name,rows)
 row=rows[0];assert row['at']==start and row['frames']==end-start and row['frames']==row['count']
 result[name]=dict(first=start,end_exclusive=end,source=row['source'],source_sha256=digest(root/row['source']),source_first=row['first'],length=end-start,source_step=1)
 for j in np.linspace(start,end-1,16,dtype=int):marks[int(j)]=name
 sample.append((start,end))
cap=cv2.VideoCapture(str(d/'structure-screen.mp4'),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
assert cap.get(5)==24
caches={n:[] for n in ranges};last=None;near=[];deltas={n:[] for n in ranges}
for i in range(7200):
 ok,f=cap.read();assert ok,i
 assert f.shape[:2]==(600,1280)
 small=cv2.resize(f,(192,90),interpolation=cv2.INTER_AREA)
 if last is not None:
  delta=float(cv2.absdiff(small,last).mean())
  if delta<.12:near.append(i)
  for k,(a,b) in ranges.items():
   if a<i<b:deltas[k].append((i,round(delta,3)))
 last=small
 if i in marks:
  tile=cv2.resize(f,(352,165),interpolation=cv2.INTER_AREA);tc=f'{i//1440:02}:{i//24%60:02}:{i%24:02}'
  cv2.rectangle(tile,(0,0),(94,22),(28,20,18),-1);cv2.putText(tile,tc,(4,16),0,.52,(253,251,203),1,cv2.LINE_AA);caches[marks[i]].append(tile)
assert not cap.read()[0]
cap.release()
for name,tiles in caches.items():
 cv2.imwrite(str(out/('feature-'+name+'.jpg')),np.vstack([np.hstack(tiles[j:j+4]) for j in range(0,16,4)]),[cv2.IMWRITE_JPEG_QUALITY,93])
 result[name]['largest_delta']=max(deltas[name],key=lambda x:x[1]);result[name]['median_delta']=round(float(np.median([e[1] for e in deltas[name]])),3)
# Use unmodified contiguous masters and audio. No dissolves, optical flow or generated intermediate frames.
ff='';pads=''
for i,(a,b) in enumerate(sample):
 ff+=f'[0:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[v{i}];[0:a]atrim=start_sample={a*2000}:end_sample={b*2000},asetpts=PTS-STARTPTS[a{i}];'
 pads+=f'[v{i}][a{i}]'
ff+=pads+f'concat=n={len(sample)}:v=1:a=1[v][a]'
base=['-c:v','libx264','-preset','veryfast','-crf','18','-threads','2','-pix_fmt','yuv420p','-movflags','+faststart','-map_metadata','-1']
run(['-i',src,'-filter_complex',ff,'-map','[v]','-map','[a]',*base,'-c:a','aac','-b:a','192k',d/'action.mp4'])
# Repeat every decoded frame exactly twice at the original 24 fps to inspect contact.
run(['-i',d/'action.mp4','-an','-vf','settb=1/24,setpts=2*N,tpad=stop_mode=clone:stop=1,fps=fps=24:round=near','-frames:v',sum(b-a for a,b in sample)*2,*base,d/'half.mp4'])
clips={}
for n,frames in [('structure-screen',7200),('structure',7200),('action',sum(b-a for a,b in sample)),('half',2*sum(b-a for a,b in sample))]:
 path=d/(n+'.mp4')
 info=json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-show_entries','stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,sample_rate,channels,duration',path]))['streams']
 assert int(info[0]['nb_frames'])==frames and info[0]['r_frame_rate']=='24/1',(n,info)
 if n!='half':assert int(info[1]['sample_rate'])==48000 and abs(float(info[1]['duration'])-frames/24)<.05
 clips[n]=dict(bytes=path.stat().st_size,sha256=digest(path),streams=info)
(log/'screen.json').write_text(json.dumps(dict(files=clips,decoded_frames=7200,near_static_indices=near,focus=result),ensure_ascii=False,indent=2)+'\n')
print({n:v['streams'][0]['nb_frames']for n,v in clips.items()})

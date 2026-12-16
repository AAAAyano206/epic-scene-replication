"""Release check. Decode actual deliverables, check hashes and the 2:1 playback mapping."""
from pathlib import Path
import csv,hashlib,json,subprocess as sp
import cv2
import numpy as np
cv2.setNumThreads(1)
b=Path(__file__).resolve().parent;repo=b.parents[1];out=b/'outputs'
def load(name):return json.loads((b/name).read_text())
def sha(p,expected=None):
 with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 if expected:assert h==expected,p
 return h
def scan(p,want,small=False):
 info=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,duration,nb_frames,sample_rate,channels,r_frame_rate','-of','json',p]))['streams']
 assert len(info)==2 and info[0]['r_frame_rate']=='24/1' and info[1]['channels']==2 and info[1]['sample_rate']=='48000'
 assert abs(float(info[1]['duration'])-want/24)<.01
 c=cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
 n=0;frames=[];dupes=[];prev=None
 while True:
  ok,img=c.read()
  if not ok:break
  if prev is not None and np.array_equal(img,prev):dupes.append(n)
  prev=img
  if small:frames.append(cv2.resize(cv2.cvtColor(img,cv2.COLOR_BGR2GRAY),(176,84),interpolation=cv2.INTER_AREA))
  n+=1
 c.release(); assert n==want,(p,n,want)
 return dict(sha256=sha(p),decoded=n,identical_frame_indices=dupes,streams=info),np.array(frames,dtype=np.float32)
f=load('logs/finish.json');cfg=load('logs/camera.json');edit=load('edit.json')
old=load('../2026-12-15-blackbox/edit.json')
for k in ['edit','audio','dialogue']:sha(repo/f[k]['path'],f[k]['sha256'])
for key,s in [('master',''),('screen','-screen')]:
 assert f[key]['frames']==7200 and f[key]['seconds']==f[key]['audio_seconds']==300
 sha(out/('recast'+s+'.mp4'),f[key]['sha256'])
for r in cfg['images']:
 sha(out/'frames'/(r['name']+'.png'),r['sha256'])
 sha(b/'prompts'/(r['name']+'-image.txt'),r['prompt_sha256'])
for r in cfg['videos']:
 sha(out/'takes'/(r['name']+'.mp4'),r['sha256'])
 sha(b/'prompts'/(r['name']+'.txt'),r['prompt_sha256'])
 sha(out/'frames'/r['first_frame'],r['image_sha256'])
lines=load('logs/lineup.json');samples=load('logs/sessions.json')
for a in samples:sha(repo/'.runtime/recast'/a['stage']/(a['id']+'.wav'),a['sha256'])
cast={(z['role'],z['voice']) for z in lines}
assert len(cast)==len(set(x[1] for x in cast))==len(set(x[0] for x in cast))==7
cues=list(csv.DictReader((b/'captions.tsv').open(),delimiter='\t'))
assert len(cues)==57 and all(0<=float(q['start'])<float(q['end'])<=300 for q in cues)
assert all(float(a['end'])<=float(z['start']) for a,z in zip(cues,cues[1:]))
assert all(t['repeated_output_frames']==0 for t in f['shots'])
screen,_=scan(out/'recast-screen.mp4',7200)
ab,_=scan(out/'performance-ab.mp4',sum(x['frames'] for x in load('logs/performance-ab.json')))
slow,imgs=scan(out/'impact-1x-05x.mp4',621,True)
delta=np.abs(imgs[:207].repeat(2,axis=0)-imgs[207:]).mean(axis=(1,2))
assert delta.max()<1
slow.update(peak_luma_mae=float(delta.max()),avg_luma_mae=float(delta.mean()),grid='176x84 grayscale, 0..255')
new={r['name'] for r in cfg['videos']}
frames={key:sum(r['frames'] for r in edit if r['take']==key) for key in sorted(new)}
result=dict(master=f['master'],screen=screen,ab=ab,slow=slow,changed=[i for i,(x,y) in enumerate(zip(edit,old),1) if x!=y],shots=len(edit),new_frames=frames,added_seconds=sum(frames.values())/24,dialogue=len(lines),subtitles=len(cues),takes=len(samples),cast=dict(sorted(cast)),previous_sha256=sha(b.parent/'2026-12-15-blackbox/outputs/second-track-screen.mp4'))
(b/'logs/release.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
print(len(result['changed']),'changes',frames,result['added_seconds'],'s',len(screen['identical_frame_indices']),'identical, slow error',float(delta.max()))

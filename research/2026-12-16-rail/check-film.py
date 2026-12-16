"""Decode the full film and export time-labelled inspection frames and a short reel."""
import json,cv2,numpy as np,subprocess as sp,sys
from pathlib import Path
w=Path(__file__).resolve().parent;d=w/'outputs';out=w/'shots'
cv2.setNumThreads(1)
points=[[35,44,66,72.9,74.78,78.98,81.5,92,118.7,119.3,120.3,121.8,122.28,122.92,124.1,125.9],
 [135.7,137.33,144,151.9,167,168.93,169.95,170.47,171.3,172.98,174.58,175.94,183.9,185.04,186.5,189.84],
 [192.45,193.58,194.28,195.64,196.63,197.7,200.48,201.72,202.8,203.86,204.12,204.54,205.54,207.33,213.3,217.15],
 [240.54,241.84,243.34,245.54,254.41,255.63,258.63,261.93,264.6,278.36,279.3,282.62,285.6,287.35,289.55,297.34]]
frames={round(t*24):t for group in points for t in group};gallery={};doubles=[];last=None
rev='--revision' in sys.argv
prefix='revision' if rev else 'feature'
path=d/('revision-screen.mp4' if rev else 'rail-screen.mp4')
cap=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2]);assert cap.isOpened()
for i in range(7200):
 ok,f=cap.read();assert ok,i
 gray=cv2.cvtColor(cv2.resize(f,(192,90),interpolation=3),cv2.COLOR_BGR2GRAY)
 if last is not None and cv2.absdiff(gray,last).mean()<0.08:doubles.append(i)
 last=gray
 if i in frames:
  g=cv2.resize(f,(360,169),interpolation=3);cv2.rectangle(g,(0,0),(84,18),(12,12,12),-1)
  t=frames[i];cv2.putText(g,f'{int(t//60):02d}:{t%60:05.2f}',(4,14),0,.46,(245,245,245),1,16)
  gallery[t]=g
assert not cap.read()[0];cap.release()
for i,group in enumerate(points,1):
 cv2.imwrite(str(out/f'{prefix}-{i}.jpg'),np.vstack([np.hstack([gallery[t]for t in group[j:j+4]])for j in range(0,len(group),4)]))
(w/'logs'/('revision-decode.json' if rev else 'decode.json')).write_text(json.dumps(dict(inspection=points,decoded=7200,near_duplicates=doubles,threshold='mean luma difference < 0.08 on 192x90 frame'),indent=1))
print('decoded 7200',len(doubles),'near-duplicates',doubles[:14],flush=True)
if '--reel' in sys.argv:
 spans=[(117,126),(135,139),(166,176),(191,198),(200,208),(239,247),(254,261),(278,285)]
 assert sum(b-a for a,b in spans)==60
 cmd=['ffmpeg','-v','error','-y','-nostdin','-filter_complex_threads','1']
 chains=[];labels=[]
 for i,(a,b) in enumerate(spans):
  cmd+=['-threads','1','-ss',str(a),'-t',str(b-a),'-i',str(path)]
  chains.extend([f'[{i}:v]setpts=PTS-STARTPTS[v{i}]',f'[{i}:a]asetpts=PTS-STARTPTS,afade=in:d=0.04,afade=out:st={b-a-.06}:d=0.06[a{i}]'])
  labels.append(f'[v{i}][a{i}]')
 chains.append(''.join(labels)+f'concat=n={len(spans)}:v=1:a=1[v][a]')
 sp.run(cmd+['-filter_complex',';'.join(chains),'-map','[v]','-map','[a]','-threads','2','-c:v','libx264','-crf','19','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',str(d/('revision-minute.mp4' if rev else 'minute.mp4'))],check=True)
if '--watch' in sys.argv:
 if not rev: raise SystemExit('--watch requires --revision')
 sp.run(['ffmpeg','-hide_banner','-nostdin','-loglevel','error','-y','-threads','2',
         '-i',str(d/'revision.mp4'),'-vf','scale=1024:480:flags=lanczos',
         '-c:v','libx264','-threads','2','-preset','veryfast','-crf','21',
         '-maxrate','2000k','-bufsize','4000k','-pix_fmt','yuv420p',
         '-c:a','aac','-b:a','160k','-movflags','+faststart',str(d/'watch.mp4')],check=True)

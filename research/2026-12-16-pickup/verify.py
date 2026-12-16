"""Check the two local masters, both presentation copies and the paired excerpt."""
from pathlib import Path
import json,hashlib,subprocess as sp,sys
import cv2, numpy as np
cv2.setNumThreads(1)
b=Path(__file__).resolve().parent;root=b.parents[1]
v=b.parent/'2026-12-15-recast'
def load(p):return json.loads(p.read_text())
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def audio(p):
 return sp.check_output(['ffmpeg','-v','error','-nostdin','-threads','1','-i',p,'-map','0:a:0','-c:a','copy','-f','hash','-hash','sha256','-']).decode().strip().split('=')[1]
def packet_hash(p):
 raw=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_packets','-show_data_hash','sha256','-show_entries','packet=pts_time,data_hash','-of','csv=p=0',p])
 rows={}
 for line in raw.decode().splitlines():
  s,code=line.split(',');at=round(float(s)*24);assert at not in rows
  rows[at]=code
 assert sorted(rows)==list(range(7200))
 return rows
prev=v/'outputs/recast-screen.mp4';new=b/'outputs/pickup-screen.mp4'
orig=v/'outputs/recast.mp4';master=b/'outputs/pickup.mp4';comp=b/'outputs/picture-ab.mp4'
old=load(v/'logs/finish.json');current=load(b/'logs/finish.json')
pairs=load(b/'logs/picture-ab.json')
for p,d,kind in [(prev,old,'screen'),(new,current,'screen'),(orig,old,'master'),(master,current,'master')]:
 assert sha(p)==d[kind]['sha256'] and d[kind]['frames']==7200 and d[kind]['seconds']==d[kind]['audio_seconds']==300
assert pairs['upper']==old['screen']['sha256'] and pairs['lower_audio']==current['screen']['sha256'] and pairs['sha256']==sha(comp)
assert current['audio']==old['audio'] and current['dialogue']==old['dialogue']
assert current['edit']['sha256']==sha(b/'edit.json')
assert all(s['repeated_output_frames']==0 for s in current['shots'])
pcm=[audio(x) for x in (prev,new,master,orig)];assert len(set(pcm))==1
r=load(b/'logs/replacements.json');assert [s['shot'] for s in r]==[19,20,21,22,30,32,42,45,47,65]
before=packet_hash(orig);after=packet_hash(master)
expected={n for s in r for n in range(s['from_frame'],s['to_frame_exclusive'])}
diff={n for n,code in before.items() if code!=after[n]};assert diff<=expected,(sorted(diff-expected)[:30])
assert {44*24,66*24,92*24}<=diff
data=dict(v5=old['screen'],release=current['screen'],master=current['master'],comparison=pairs['sha256'],same_encoded_audio=pcm[0],modified_slots=len(r),affected_frames=len(expected),changed_video_packets=len(diff),identical_outside_edits=7200-len(expected),unintended_changes=sorted(diff-expected))
(b/'logs/release.json').write_text(json.dumps(data,indent=2)+'\n')
print(data['same_encoded_audio'],len(diff),len(expected),7200-len(expected))
def capture(file,times,w):
 c=cv2.VideoCapture(str(file),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1]);res=[]
 for sec in times:
  c.set(cv2.CAP_PROP_POS_FRAMES,round(24*sec));ok,im=c.read()
  assert ok and round(c.get(1))==round(24*sec)+1
  res.append(cv2.resize(im,(w,round(w*15/32)),interpolation=cv2.INTER_AREA))
 c.release()
 return res
times=[44,66,92]
a=capture(prev,times,608);z=capture(new,times,608)
rows=[]
for t,x,y in zip(times,a,z):
 for name,im in [('V5',x),('V6',y)]:
  cv2.rectangle(im,(0,0),(145,30),(19,22,29),-1)
  cv2.putText(im,f'{name}   {t//60:02}:{t%60:02}',(10,22),cv2.FONT_HERSHEY_SIMPLEX,.65,(165,234,208) if name=='V6' else (120,187,255),1,16)
 rows.append(np.hstack((x,y)))
cv2.imwrite(str(b/'three-cuts.jpg'),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,94])

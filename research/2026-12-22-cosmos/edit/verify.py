"""Decode every movie, check cadence, trims & frame uniqueness and record hashes."""
from pathlib import Path
import hashlib,json,subprocess as sp,sys,cv2 as cv
from fractions import Fraction
import numpy as np
from compare import base,paths,ev,former,outputs
cv.setNumThreads(1)
def sha(p):
    with p.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def probe(p):
    data=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name,codec_type,width,height,r_frame_rate,duration,nb_frames:frame=best_effort_timestamp_time','-of','json',str(p)]))
    assert len(data['streams'])==1 and data['streams'][0]['codec_type']=='video',p
    s=data['streams'][0]
    rate=Fraction(s['r_frame_rate']);n=int(s['nb_frames'])
    stamps=[float(x['best_effort_timestamp_time']) for x in data['frames']]
    if p.name=='singles.mp4':
        assert len(stamps)==n==648 and abs(float(s['duration'])-24)<.0001
        assert max(abs(t-(i/30 if i<360 else 12+(i-360)/24)) for i,t in enumerate(stamps))<.00001
    else:
        assert len(stamps)==n and max(abs(t-i/rate) for i,t in enumerate(stamps))<.00001,p
    cap=cv.VideoCapture(str(p));seen=set();nread=0;delta=[];prev=None;hdr=None
    while True:
        ok,img=cap.read()
        if not ok:break
        if nread==0:hdr=img.shape
        seen.add(hashlib.sha256(img.tobytes()).digest())
        low=cv.resize(cv.cvtColor(img,cv.COLOR_BGR2GRAY),(320,150),interpolation=cv.INTER_AREA)
        if prev is not None:delta.append(float(cv.absdiff(low,prev).mean()))
        prev=low;nread+=1
    cap.release();assert nread==n,p
    if p.name!='singles.mp4' and (p.parent==outputs or p.parent.name=='controls'):
        length=20 if p.stem.endswith('-5x') else 4
        assert n==120 and n==rate*length,p
        assert abs(float(s['duration'])-length)<.0001
    s.update(sha256=sha(p),unique_decoded=len(seen),max_gray_change=round(max(delta),3),max_change_frame=int(np.argmax(delta))+1)
    return s
if __name__=='__main__':
    records={}
    for p in sorted(set(paths.values())|set(base.rglob('*.mp4'))|{former/'ground'/'ground-120.mp4'}):
        r=probe(p); print(p.name,r['nb_frames'],r['unique_decoded'],r['r_frame_rate'],r['duration'],flush=True)
        records[str(p.relative_to(base.parent))]=r
    (ev/'files.json').write_text(json.dumps(records,indent=2)+'\n')

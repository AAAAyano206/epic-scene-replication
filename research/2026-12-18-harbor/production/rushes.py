"""Encode verified renders at their delivery rate, without creating intermediate images."""
import cv2 as cv,hashlib,json,sys,subprocess as sp
from pathlib import Path
import numpy as np
h=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(h.parent/'2026-12-17-switchyard/stage'))
from stock import print_frame
cv.setNumThreads(1)
def film(d,name,start,end,hz,audio=None,offset=0):
    files=[d/f'{k:04d}.jpg' for k in range(start,end)]
    assert len(files)==len(set(files)) and all(f.is_file() and f.stat().st_size>1000 for f in files)
    y,x=cv.imread(str(files[0])).shape[:2]
    dest=h/'outputs'/(name+'.mp4')
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{x}x{y}','-r','24','-i','pipe:0']
    if audio:
        assert hz==24
        cmd+=['-ss',str(offset),'-t',str(len(files)/24),'-i',str(audio),'-map','0:v','-map','1:a','-c:a','aac','-b:a','224k']
    cmd+=['-filter_threads','1','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-crf','16','-threads','3','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(dest)]
    proc=sp.Popen(cmd,stdin=sp.PIPE);hashes=[];movement=[];prev=None
    try:
        for i,f in enumerate(files):
            img=cv.imread(str(f));assert img.shape==(y,x,3)
            hashes.append(hashlib.sha256(f.read_bytes()).hexdigest())
            small=cv.resize(img,(240,105),interpolation=cv.INTER_AREA)
            if prev is not None:movement.append(round(float(cv.absdiff(small,prev).mean()),5))
            prev=small
            proc.stdin.write(print_frame(img,i+start).tobytes())
    finally:
        proc.stdin.close();assert not proc.wait()
    assert len(set(hashes))==len(files) and min(movement)>0
    dec=cv.VideoCapture(str(dest));decoded=[]
    while True:
        ok,im=dec.read()
        if not ok:break
        decoded.append(hashlib.sha256(im).hexdigest())
    dec.release();assert len(decoded)==len(set(decoded))==len(files)
    audit=dict(first=start,last=end-1,input_rate=hz,playback_rate=24,source_frame_sha256=hashes,preview_l1=movement,decoded_count=len(decoded),sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
    (h/'evidence'/(name+'.json')).write_text(json.dumps(audit,indent=1)+'\n')
    print(name,len(files),x,y,min(movement),max(movement),flush=True)
if __name__=='__main__':
    film(Path(sys.argv[1]),sys.argv[2],*map(int,sys.argv[3:6]),*sys.argv[6:])

"""Retain the rejected first print, including the visible rail above the hood."""
import subprocess as sp,cv2 as cv,hashlib,json
from pathlib import Path
D=Path(__file__).resolve().parents[1];T=D.parents[1]/'.runtime/slipway'
audio=T.parent/'harbor/editorial/premiere/feature.wav'
out=D/'outputs/review.mp4'
cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x588','-r','24','-i','pipe:0','-ss','266','-t','13','-i',str(audio),'-filter_threads','1','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-crf','16','-threads','3','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','224k','-movflags','+faststart',str(out)]
proc=sp.Popen(cmd,stdin=sp.PIPE)
for i in range(6120,7680,5):proc.stdin.write(cv.imread(str(T/f'done/{i}.jpg')).tobytes())
proc.stdin.close();assert proc.wait()==0
cap=cv.VideoCapture(str(out));assert int(cap.get(7))==312
check=set()
for i in range(312):
 ok,v=cap.read();assert ok
 check.add(hashlib.sha256(v).digest())
assert len(check)==312
(D/'evidence/review.json').write_text(json.dumps(dict(count=312,rate=24,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),rejected=[6780,6785,7065]),indent=2)+'\n')

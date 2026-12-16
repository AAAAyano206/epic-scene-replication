"""Decode two full-screen exports at matching frame numbers, with no time remap."""
import cv2, numpy as np, json, hashlib, subprocess as sp, os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
cv2.setNumThreads(1)
w=Path(__file__).resolve().parent
a=w.parent/'2026-12-16-impact/outputs/impact-screen.mp4'
b=w/'outputs/structure-screen.mp4'
out=w/'outputs/compare.mp4'
labels={'crossing':'道口急刹','scrape':'隧道擦碰','squeeze':'挤压与脱离','roll':'同车翻覆','bridge':'桥面车损','fork':'追车错过出口','quay':'码头停车'}
windows=json.loads((w/'focus.json').read_text())
windows['squeeze'][1]=4806
windows={'light':(1411,1501),'scrape':windows['scrape'],'squeeze':(4536,4806),'roll':windows['roll'],'quay':windows['quay']}
labels['light']='湿路车灯与白条'
font=ImageFont.truetype(os.getenv('CJK_FONT','/System/Library/Fonts/Supplemental/Arial Unicode.ttf'),23)
def heading(name):
 title=Image.new('RGB',(1536,56),'#101418');d=ImageDraw.Draw(title)
 d.text((24,10),'第八版    /    '+labels[name],font=font,fill='#e8eaef')
 d.text((792,10),'第九版    /    '+labels[name],font=font,fill='#ffcf7e')
 return cv2.cvtColor(np.asarray(title),cv2.COLOR_RGB2BGR)
caps=[cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1]) for p in (a,b)]
assert all(c.get(5)==24 and int(c.get(7))==7200 for c in caps)
encoder=sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1536x416','-r','24','-i','-','-an','-c:v','libx264','-threads','2','-crf','17','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',out],stdin=sp.PIPE)
for key,(lo,hi) in windows.items():
 head=heading(key)
 for c in caps:assert c.set(1,lo)
 for i in range(lo,hi):
  panels=[]
  for c in caps:
   ok,frame=c.read();assert ok and int(c.get(1))==i+1
   panels.append(cv2.resize(frame,(768,360),interpolation=cv2.INTER_AREA))
  canvas=np.vstack((head,np.hstack(panels)))
  for x in (596,1364):
   cv2.putText(canvas,f'{i//1440:02}:{i//24%60:02}:{i%24:02}',(x,36),cv2.FONT_HERSHEY_SIMPLEX,.75,(240,240,238),1,cv2.LINE_AA)
  encoder.stdin.write(canvas.tobytes())
encoder.stdin.close();assert encoder.wait()==0
for c in caps:c.release()
check=cv2.VideoCapture(str(out));n=sum(e-s for s,e in windows.values())
assert int(check.get(7))==n and check.get(5)==24;check.release()
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
(w/'logs/compare.json').write_text(json.dumps(dict(source_sha256=[sha(a),sha(b)],frames=n,seconds=n/24,windows=windows,sha256=sha(out)),indent=2)+'\n')
print('matching source frames',n)

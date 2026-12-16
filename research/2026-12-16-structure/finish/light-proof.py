"""Equal-framing source check of both paint and ground. Each source sample is held for two frames."""
from pathlib import Path
import cv2,numpy as np,hashlib,subprocess as sp,os,json
from PIL import Image,ImageDraw,ImageFont
cv2.setNumThreads(1)
w=Path(__file__).resolve().parents[1];here=w/'finish'
pairs=[w.parent/'2026-12-15-crossing/outputs/takes/pair.mp4',here/'pair-final.mp4']
def cap(f):return cv2.VideoCapture(str(f),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
font=os.environ.get('CJK_FONT','/System/Library/Fonts/Hiragino Sans GB.ttc')
headline=ImageFont.truetype(font,24);label=ImageFont.truetype(font,18)
t=Image.new('RGB',(1456,66),(14,21,30));draw=ImageDraw.Draw(t)
for j,title in enumerate(['原始镜头','重做白条与灯影']):
 u=j*736
 draw.rectangle((u+18,20,u+22,45),fill=('#949fa8' if not j else '#6bd0c0'))
 draw.text((u+38,13),title,font=headline,fill='#eef1f4')
 draw.text((u+494,19),'01:00　同画幅 · 半速',font=label,fill='#bfccd3')
header=np.asarray(t)[:,:,::-1]
cs=[cap(k) for k in pairs];frame=np.zeros((630,1456,3),np.uint8);frame[:66]=header
for c in cs:c.set(1,62)
dest=w/'outputs/paint-half.mp4'
p=sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-s','1456x630','-r','24','-pix_fmt','bgr24','-i','-','-an','-pix_fmt','yuv420p','-c:v','libx264','-threads','2','-crf','15','-preset','veryfast','-movflags','+faststart',dest],stdin=sp.PIPE)
for k in range(62,127):
 for j,c in enumerate(cs):
  ok,x=c.read();assert ok and int(c.get(1))==k+1
  frame[66:,736*j:736*j+720]=x[204:768,:720]
 if k==81:cv2.imwrite(str(here/'paired.jpg'),frame,[cv2.IMWRITE_JPEG_QUALITY,95])
 for n in range(2):p.stdin.write(frame.tobytes())
p.stdin.close();assert p.wait()==0
for c in cs:c.release()
c=cap(dest);a=[]
for k in range(65):
 ok,u=c.read();ok2,v=c.read();assert ok and ok2
 a.append(float(cv2.absdiff(u,v).mean()))
assert not c.read()[0] and max(a)<2;c.release()
(here/'inspect.json').write_text(json.dumps(dict(sha256=sha(dest),inputs=[sha(f) for f in pairs],source_frames_inclusive=[62,126],crop_xywh=[0,204,720,564],frames=130,fps=24,max_pair_error=max(a)),indent=1)+'\n')

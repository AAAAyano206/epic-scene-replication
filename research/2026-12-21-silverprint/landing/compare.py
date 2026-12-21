"""Two synchronized native views, 0.5x. The graph uses measured post-shader heights."""
from pathlib import Path
import numpy as np, cv2 as cv, subprocess as sp
from PIL import Image,ImageDraw,ImageFont
cv.setNumThreads(1)
D=Path(__file__).resolve().parent
S=D.parent/'suspension'
readers=[cv.VideoCapture(str(p))for p in (S/'coupled-120.mp4',D/'settle-120.mp4')]
a,b=[np.loadtxt(p/'height.tsv',skiprows=1) for p in (S,D)]
assert np.array_equal(a[:66],b[:66])
H,W=1008,1920
f=ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',29)
t=ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',22)
blank=Image.new('RGB',(W,H),'#10171e')
g=ImageDraw.Draw(blank)
for j,(name,color) in enumerate([('原动作    车顶着地后反弹','#ffbc75'),('复算    保留翻滚，重算竖直运动','#71dcca')]):
 g.text((24+960*j,20),name,fill=color,font=f)
g.text((28,786),'车身最低点离地高度    /    毫米',fill='#e5ebf0',font=f)
g.text((28,839),'120 帧原生采样     0.5 倍速',fill='#abbfcc',font=t)
g.text((28,884),'两侧均为物理渲染',fill='#abbfcc',font=t)
def xx(i):return int(520+(i-165)*7.35)
def yy(v):return 958-round(min(.1,v)*1800)
for m in [0,35,70,100]:
 y=yy(m/1000);g.line((520,y,1880,y),fill='#2b3a45',width=1)
 g.text((457,y-12),str(m),fill='#b1c5d0',font=t)
for k,v in enumerate([a,b]):
 g.line([(xx(i),yy(z))for i,_,_,z,_,_ in v[:185]],fill=['#ffbc75','#71dcca'][k],width=4)
for i,txt in [(177,'车顶响应'),(230,'重新求解'),(282,'原反弹峰值')]:
 g.text((xx(i)-40,964),txt,font=t,fill='#bed0dd')
base=cv.cvtColor(np.asarray(blank),cv.COLOR_RGB2BGR)
e=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1008','-r','60','-i','-','-pix_fmt','yuv420p','-an','-c:v','libx264','-threads','3','-crf','16','-preset','fast','-movflags','+faststart',str(D/'compare.mp4')],stdin=sp.PIPE)
for i in range(350):
 if i<110:
  for c in readers:assert c.grab()
  continue
 canvas=base.copy()
 for j,c in enumerate(readers):
  ok,im=c.read();assert ok
  canvas[74:754,6+960*j:954+960*j]=cv.resize(im[60:624,338:1124],(948,680),interpolation=cv.INTER_CUBIC)
  h='--' if i<165 else f'{[a,b][j][i-165,3]*1000:5.1f}'
  cv.putText(canvas,f'{i/120:.3f}s    {h} mm',(595+960*j,47),cv.FONT_HERSHEY_DUPLEX,.83,(205,209,213),1,cv.LINE_AA)
 if i>=165:cv.line(canvas,(xx(i),768),(xx(i),958),(245,251,255),2)
 if i==282:cv.imwrite(str(D/'peak.jpg'),canvas)
 e.stdin.write(canvas.tobytes())
e.stdin.close();assert e.wait()==0
for c in readers:c.release()

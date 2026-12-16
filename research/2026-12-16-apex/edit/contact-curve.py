"""Synchronized, isolated slow-motion inspection. No overlay enters the film."""
from pathlib import Path
import os,json,subprocess as sp
import numpy as np, cv2 as cv
from PIL import Image,ImageDraw,ImageFont
cv.setNumThreads(1)
home=Path(__file__).resolve().parents[1]
data=json.loads((home/'physics/shot-087-96hz.json').read_text())['frames']
force=[row['contact']['normal_force_n']/1000 for row in data]
lo,hi=36,228
spec=os.environ.get('CJK_FONT','/System/Library/Fonts/Hiragino Sans GB.ttc')
fonts={n:ImageFont.truetype(spec,n)for n in (16,18,21,26,30)}
teal=(86,225,209)
gold=(255,193,91)
ash=(161,182,193)
paper=(239,244,243)
def tx(d,p,s,n=18,c=ash,anchor='lm'):
    d.text(p,s,font=fonts[n],fill=c,anchor=anchor)
def co(i):
    return 410+(i-lo)*(1232-410)/(hi-lo-1),round(776-120*force[i]/30)
overlay=Image.new('RGB',(1280,840),(11,20,29))
d=ImageDraw.Draw(overlay)
tx(d,(42,39),'第二轨    /    侧挤',26,paper)
tx(d,(1236,40),'车体局部  ·  每秒 96 次三维投影  ·  四分之一速',18,ash,'rm')
tx(d,(42,612),'法向接触力    /    模拟值',18,ash)
for k in [0,10,20,30]:
    y=776-k*4
    d.line([(410,y),(1232,y)],(45,64,76),1)
    tx(d,(396,y),str(k),16,ash,'rm')
for i in (48,96,144,192):
    x=co(i)[0]
    d.line([(x,657),(x,777)],(37,55,65))
    tx(d,(x,803),'%.2f s'%(i/96.),16,ash,'mm')
d.line([co(i) for i in range(lo,hi)],(89,113,132),3)
tx(d,(410,611),'求解时间',16,ash)
tx(d,(1230,611),'以接触镜头起点为零，曲线未放大次峰',16,ash,'rm')
cap=cv.VideoCapture(str(home/'cinema/witness.mp4'),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
cap.set(cv.CAP_PROP_POS_FRAMES,lo)
args=['ffmpeg','-v','error','-y','-nostdin','-filter_threads','1','-f','rawvideo','-s','1280x840','-pix_fmt','rgb24','-r','24','-i','-','-ss','1.5','-t','8','-i',home/'sound/contact-quarter.m4a','-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-threads','2','-c:a','aac','-b:a','224k','-movflags','+faststart',home/'outputs/load.mp4']
with sp.Popen(args,stdin=sp.PIPE) as proc:
    for i in range(lo,hi):
        ok,f=cap.read()
        assert ok and round(cap.get(cv.CAP_PROP_POS_FRAMES))==i+1
        o=overlay.copy()
        o.paste(Image.fromarray(f[48:548,:,::-1]),(0,78))
        d=ImageDraw.Draw(o)
        color=gold if force[i]>0 else teal
        tx(d,(41,668),f'{force[i]:05.2f}  kN',30,color)
        tx(d,(42,721),f'{i/96:05.3f} 秒     /    第 {i:03} 格',18,paper)
        name=('靠近' if i<96 else '首次接触' if i<=125 else '卸力' if i<143 else '再次接触' if i<=151 else '分离')
        tx(d,(42,773),name,21,color)
        x,y=co(i)
        if i>lo:d.line([co(k) for k in range(lo,i+1)],teal,3)
        d.line([(x,645),(x,780)],color,2)
        d.ellipse((x-6,y-6,x+6,y+6),fill=color)
        if i==102:o.save(home/'evidence/load.jpg',quality=93)
        proc.stdin.write(o.tobytes())
    proc.stdin.close()
    assert proc.wait()==0
cap.release()

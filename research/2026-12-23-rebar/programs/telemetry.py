"""Read-only review print. No marks or corrections in the picture area."""
from props import a,p
from review import E,O,check
from PIL import Image, ImageFont, ImageDraw
import cv2 as cv,numpy as np,subprocess as sp,json
W=1344
f=O/'loads-slow.mp4'
src=cv.VideoCapture(str(O/'support-120.mp4'))
pipe=sp.Popen(['ffmpeg','-loglevel','error','-nostdin','-y','-f','rawvideo','-s','1344x820','-pix_fmt','bgr24','-r','30','-i','-','-an','-c:v','libx264','-threads','3','-pix_fmt','yuv420p','-preset','veryfast','-crf','14','-movflags','+faststart',str(f)],stdin=sp.PIPE)
fonts=[ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',sz) for sz in (18,21)]
seq=[a.door*1000,p.force.sum(1)/1000,np.stack([a.p0,a.p1,a.p2,a.p3]).max(0)*1000,a.vy]
labels=['左门旧伤  /  mm','车顶法向载荷  /  kN','顶柱最大永久压缩  /  mm','纵向速度  /  m/s']
pal=['#7adad0','#ffbc77','#e49396','#91beff']
strip=Image.new('RGB',(W,196),'#0f161d');pen=ImageDraw.Draw(strip)
for j,s in enumerate(seq):
    x=28+327*j
    pen.text((x,54),labels[j],font=fonts[0],fill='#ced6e0')
    pen.line((x,174,x+289,174),fill='#354453')
    pen.line([(x+289*i/479,174-54*v/s.max())for i,v in enumerate(s)],fill=pal[j],width=2)
pen.line((27,43,1316,43),fill='#344552')
for i in range(480):
    ok,pic=src.read();assert ok
    bar=strip.copy();pen=ImageDraw.Draw(bar)
    pen.text((27,10),'REBAR   /   四倍慢放    ·    三维求解器记录    ·    车体接触与滑移',font=fonts[1],fill='#f5f4ef')
    pen.text((1317,22),f'{i:03d} / 479     |     {i/120:.3f} s',font=fonts[1],anchor='rm',fill='#f5f4ef')
    for j,s in enumerate(seq):
        x=28+327*j;pos=x+289*i/479
        pen.text((x,81),f'{s[i]:.1f}',font=fonts[1],fill=pal[j])
        pen.line((pos,115,pos,179),fill='#f5f4ef',width=1)
    pipe.stdin.write(pic.tobytes());pipe.stdin.write(np.asarray(bar)[:,:,::-1].tobytes())
pipe.stdin.close();assert pipe.wait()==0
report=check(f)
assert report['frames']==480 and report['seconds']==16
(E/'loads-audit.json').write_text(json.dumps(report,indent=1)+'\n')

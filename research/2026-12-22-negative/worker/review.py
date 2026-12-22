"""Read the actual released frames. Never mix plates when making the candidate."""
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import subprocess as sp
import sys,os
cv.setNumThreads(1)
root=Path(__file__).resolve().parents[1]
out=root/'outputs'
ev=root/'evidence'
b=root.parent/'2026-12-22-bearing'
c=root.parent/'2026-12-21-fourway'
chosen=sys.argv[1] if len(sys.argv)>1 else None
movies={'bearing':b/'outputs/final.mp4','c3':c/'outputs/c3.mp4','cosmos':b/'outputs/seat.mp4','guide':b/'inputs/seated.mp4','prior':b/'outputs/seated.mp4'}
def stream(label):
    cap=cv.VideoCapture(str(movies.get(label,out/(label+'.mp4'))))
    fps=round(cap.get(5))
    assert fps in [24,30]
    for f in range(96):
        while cap.get(1)<(f*fps+12)//24:assert cap.grab()
        ok,im=cap.read();assert ok
        yield im
    cap.release()
def tile(k,w=768,h=356):
    return cv.resize(k,(w,h),interpolation=cv.INTER_AREA)
def label(text,selected,w=768,h=46):
    strip=Image.new('RGB',(w,h),'#12181e')
    face=ImageFont.truetype(os.environ.get('FONT','/System/Library/Fonts/STHeiti Medium.ttc'),22)
    draw=ImageDraw.Draw(strip)
    ink='#e7edef' if not selected else '#ffc77c'
    draw.rectangle((0,9,4,h-9),fill=ink)
    draw.text((16,10),text,fill=ink,font=face)
    return np.array(strip)[:,:,::-1]
def compare(takes,labels,stem):
    controls=[stream(k) for k in takes]
    banners=[label(s,k==chosen) for s,k in zip(labels,takes)]
    def line(l,r):return np.hstack((l,r))
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-s','1536x804','-r','24','-pix_fmt','bgr24','-i','-','-an','-threads','2','-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',str(out/(stem+'.mp4'))]
    pipe=sp.Popen(cmd,stdin=sp.PIPE)
    for i,images in enumerate(zip(*controls)):
        panels=[np.vstack((k,tile(v))) for k,v in zip(banners,images)]
        frame=np.vstack([line(*panels[:2]),line(*panels[2:])])
        for x,y in [(648,31),(1416,31),(648,433),(1416,433)]:
            cv.putText(frame,'%05.3f s'%(i/24),(x,y),cv.FONT_HERSHEY_SIMPLEX,.56,(164,172,177),1,cv.LINE_AA)
        pipe.stdin.write(frame.tobytes())
        if i in (20,40,64):cv.imwrite(str(ev/(stem+'-%02d.jpg'%i)),frame,[cv.IMWRITE_JPEG_QUALITY,93])
    pipe.stdin.close();assert pipe.wait()==0
def slow():
    # Each display frame comes from one source frame. No flow or blending.
    sp.run(['ffmpeg','-loglevel','error','-y','-threads','2','-i',str(out/(chosen+'.mp4')),'-vf','setpts=4*PTS','-r','6','-an','-c:v','libx264','-pix_fmt','yuv420p','-threads','2','-crf','12','-movflags','+faststart',str(out/'slow.mp4')],check=True)
if __name__=='__main__':
    compare(['cosmos','guide','prior','bearing'],['Cosmos 深度生成','上轮 H3 引导片 · 整车覆盖','上轮 H3 输出','上轮 Bearing 成片'],'layers')
    compare(['bearing','light','firm','anchor'],['上轮 Bearing','Light · 0.022','Firm · 0.047','Anchor · 0.120'],'compare')
    slow()

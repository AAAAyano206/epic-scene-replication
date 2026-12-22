"""Create review reels with each tile's true timestamp. No new in-between frames."""
from pathlib import Path
import os,sys,subprocess as sp,cv2 as cv,numpy as np
from PIL import Image,ImageDraw,ImageFont
from measure import d,movies
cv.setNumThreads(1)
o=d/'outputs';e=d/'evidence'
font=ImageFont.truetype(os.environ.get('CJK_FONT','/System/Library/Fonts/STHeiti Medium.ttc'),24)
class Source:
    def __init__(self,p,label,tw):
        self.cap=cv.VideoCapture(str(p));self.fps=round(self.cap.get(cv.CAP_PROP_FPS));self.img=None
        assert self.fps in (24,30,120),p
        head=Image.new('RGB',(tw,48),'#10171c')
        g=ImageDraw.Draw(head);g.rectangle([20,14,24,35],fill='#68e3ca' if label.startswith('本轮') else '#efb765')
        g.text((37,11),label,font=font,fill='#f3f7fa')
        self.header=np.array(head)[:,:,::-1].copy()
    def draw(self,frame,tw,th,detail):
        index=min(4*self.fps-1,(frame*self.fps+12)//24)
        while self.cap.get(cv.CAP_PROP_POS_FRAMES)<=index:
            ok,self.img=self.cap.read(); assert ok
        im=self.img
        if detail:
            h,w=im.shape[:2]
            im=im[round(h*84/386):round(h*356/386),round(w*144/832):round(w*656/832)]
        out=np.vstack([self.header,cv.resize(im,(tw,th),interpolation=cv.INTER_AREA if tw<=im.shape[1] else cv.INTER_LINEAR)])
        cv.putText(out,f'{index/self.fps:.3f}s   F{index:03d}',(tw-214,31),cv.FONT_HERSHEY_SIMPLEX,.63,(222,215,190),1,cv.LINE_AA)
        return out
def writer(file,w,h,fps):
    return sp.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',str(fps),'-i','-','-an','-threads','3','-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-preset','fast','-movflags','+faststart',str(o/file)],stdin=sp.PIPE)
def four(file,entries,detail):
    w,h=(768,408) if detail else (960,446)
    enc=writer(file+'.mp4',w*2,(h+48)*2,6 if detail else 24)
    sources=[Source(P[key],label,w) for key,label in entries]
    for n in range(96):
        tiles=[z.draw(n,w,h,detail) for z in sources]
        frame=np.vstack([np.hstack(tiles[:2]),np.hstack(tiles[2:])])
        if n in (0,15,20,28,36,41,43,47,60,84,95):
            cv.imwrite(str(e/(file+'-%03d.jpg'%n)),frame,[cv.IMWRITE_JPEG_QUALITY,94])
        enc.stdin.write(frame.tobytes())
    for z in sources:z.cap.release()
    enc.stdin.close();assert enc.wait()==0
if __name__=='__main__':
    P=movies()
    select=sys.argv[1];other=sys.argv[2]
    assert cv.VideoCapture(str(P[select])).get(cv.CAP_PROP_FPS)==24
    four('compare',[('axle','上轮  /  Axle'),('c3','C3  /  摄影参考'),('seat' if other=='seated' else 'rain','本轮  /  Cosmos 雨景深度'),(select,'本轮合成与摄影')],False)
    four('parts',[('plate','新受力底片  /  120 Hz'),('axle','上轮  /  Axle'),(other,'本轮生成  /  '+other),(select,'本轮合成与摄影')],True)
    for key,output,rate in [(select,'slow',6),('plate','detail-5x',24)]:
        sp.run(['ffmpeg','-nostdin','-y','-v','error','-i',str(P[key]),'-vf',f'setpts=N/({rate}*TB)','-r',str(rate),'-an','-threads','2','-c:v','libx264','-crf','14','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(o/(output+'.mp4'))],check=True)

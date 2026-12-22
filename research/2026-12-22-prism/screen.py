"""Synchronous dailies. Use the same crop and decoder frame indices in all lanes."""
from pathlib import Path
import sys,subprocess as sp,os,json
import cv2 as cv,numpy as np
from PIL import Image,ImageDraw,ImageFont
cv.setNumThreads(1)
D=Path(__file__).resolve().parent;out=D/'outputs'
names=['plain','flat','depth','shell']
def font(n):
 return ImageFont.truetype(os.environ.get('FONT','/System/Library/Fonts/STHeiti Medium.ttc'),n)
def encode(name,w,h,fps):
 return sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',str(fps),'-i','-','-an','-vcodec','libx264','-threads','3','-crf','15','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(out/(name+'.mp4'))],stdin=sp.PIPE)
def strip(width,text,n=24):
 p=Image.new('RGB',(width,48),'#0a1721');z=ImageDraw.Draw(p)
 z.rectangle((1,11,6,36),fill='#56e0bc')
 z.text((19,24),text,font=font(n),anchor='lm',fill='#e2eaf0')
 return np.asarray(p)[:,:,::-1]
def finish(p):
 p.stdin.close();assert p.wait()==0
def main(input_path=None):
 src=Path(input_path) if input_path else out
 caps=[cv.VideoCapture(str(src/(n+('-in' if input_path else '')+'.mp4'))) for n in names]
 for c in caps:assert c.isOpened() and c.get(7)==96
 titles=['A    G10 原引导','B    二维分区互动光','C    加入分层投影','D    加入车顶受力与旧伤约束']
 panels=[strip(840,t) for t in titles]
 grid=encode('projection' if input_path else 'comparison',1680,876,24)
 if not input_path:
  detail=encode('detail-slow',1680,876,6)
  bars=[strip(840,t) for t in ['A    基线  /  左门与后柱','D    融合  /  左门与后柱','A    基线  /  车顶与路面','D    融合  /  车顶与路面']]
 for i in range(96):
  a=[cap.read()[1] for cap in caps]
  def tile(pics,banners,proc,label):
   stage=np.zeros((876,1680,3),np.uint8)
   for j,frame in enumerate(pics):
    y=(j//2)*438;x=(j%2)*840
    stage[y:y+48,x:x+840]=banners[j]
    stage[y+48:y+438,x:x+840]=cv.resize(frame,(840,390),interpolation=cv.INTER_AREA if frame.shape[1]>840 else cv.INTER_CUBIC)
    cv.putText(stage,label+f'   F{i:02}',(x+618,y+32),0,.62,(191,226,89),1,cv.LINE_AA)
   proc.stdin.write(stage.tobytes())
  tile(a,panels,grid,'INPUT' if input_path else 'H3   1x')
  if not input_path:
   crops=[a[j][y:y+234,x:x+504] for x,y in [(426,174),(300,328)] for j in [0,3]]
   tile(crops,bars,detail,'H3  .25x')
 for c in caps:c.release()
 finish(grid)
 if input_path:return
 finish(detail)
 for n in names+['comparison']:
  # Timescale only. No image recompression, duplicates or interpolated frames.
  sp.run(['ffmpeg','-v','error','-y','-i',str(out/(n+'.mp4')),'-an','-c:v','copy','-bsf:v','setts=pts=4*PTS:dts=4*DTS:duration=4*DURATION','-movflags','+faststart',str(out/(n+'-slow.mp4'))],check=True)
if __name__=='__main__':main(*sys.argv[1:])

"""Side by side, without temporal interpolation, and diagnostics against projected masks."""
from pathlib import Path
import sys,subprocess as sp, json,hashlib
from PIL import Image,ImageDraw,ImageFont
import cv2,numpy as np
cv2.setNumThreads(1)
root=Path(__file__).resolve().parents[1]
out=root/'outputs'
ev=root/'evidence'
def read(path):
 c=cv2.VideoCapture(str(path))
 assert c.isOpened() and abs(c.get(cv2.CAP_PROP_FPS)-24)<.001,path
 for i in range(96):
  ok,f=c.read()
  assert ok and f.shape==(624,1344,3),(path,i)
  yield f
 assert not c.read()[0],path
 c.release()
def media(k):
 old=root.parent/'2026-12-21-fourway/outputs'
 if k in ('c3','d'):return old/(k+'.mp4')
 if k=='guide':return root/'ground/guide.mp4'
 if k=='light':return root/'light/light.mp4'
 if k=='settle':return root/'landing/settle.mp4'
 if k=='coupled':return root/'suspension/coupled.mp4'
 if k=='ratchet':return root.parent/'2026-12-21-ratchet/outputs/ratchet.mp4'
 return out/(k+'.mp4')
def compare(keys,slug):
 names={'guide':'新物理引导    落地与路肩','anchor':'I    首尾与连续物理引导','open':'J    仅首尾和文字','plate':'G    同场首尾与常规引导','frame':'H    同场首尾与动态引导','settle':'落地复算    竖直反力','c3':'C3    实拍质感参考','d':'D    运动参照','ratchet':'上一轮    左门保持','coupled':'物理版    右轮与路墩相互作用','plain':'A    六个摄影姿态','print':'B    增加实拍分区测光','impact':'C    加入右轮与路墩反力','dense':'D2    保留首尾，连续物理引导','surface':'E    连续外观','steel':'F    减弱静态明暗约束','light':'路面高光    初试过亮'}
 assert len(keys)==4
 videos=[read(media(k)) for k in keys]
 font=ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',25)

 W,H=1920,1008
 canvas=Image.new('RGB',(W,H),'#0d1117')
 draw=ImageDraw.Draw(canvas)
 for j,key in enumerate(keys):
  x,y=960*(j%2),504*(j//2)
  draw.rectangle((x+14,y+15,x+18,y+41),fill=['#f7bb61','#57cbda','#72d09d','#bfa7ff'][j])
  draw.text((x+34,y+13),names[key],font=font,fill='#f1f5f9')
 base=cv2.cvtColor(np.asarray(canvas),cv2.COLOR_RGB2BGR)
 writer=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-video_size',f'{W}x{H}','-r','24','-i','-','-an','-vcodec','libx264','-crf','15','-threads','3','-pix_fmt','yuv420p','-movflags','+faststart',str(out/(slug+'.mp4'))],stdin=sp.PIPE)
 for i in range(96):
  sheet=base.copy()
  for j,v in enumerate(videos):
   x,y=960*(j%2),504*(j//2)
   sheet[y+56:y+500,x+2:x+958]=cv2.resize(next(v),(956,444),interpolation=cv2.INTER_AREA)
   cv2.putText(sheet,f'{i/24:05.2f} s    F{i:02}',(x+729,y+36),cv2.FONT_HERSHEY_DUPLEX,.73,(190,180,169),1,cv2.LINE_AA)
  if i in (14,25,35,48):cv2.imwrite(str(ev/(slug+f'-{i:02}.jpg')),sheet,[cv2.IMWRITE_JPEG_QUALITY,92])
  writer.stdin.write(sheet.tobytes())
 writer.stdin.close()
 assert writer.wait()==0
 for v in videos:assert next(v,None) is None
if __name__=='__main__':compare(sys.argv[2:],sys.argv[1])

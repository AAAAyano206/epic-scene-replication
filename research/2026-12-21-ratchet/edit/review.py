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
 if k=='rigid':return root/'rigid/locked.mp4'
 if k in ('curb','locked'):return root/('curb' if k=='curb' else 'lock')/'locked.mp4'

 return dict(p=ev/'physics.mp4',g=root/'matte/guide.mp4').get(k,out/(k+'.mp4'))
def compare(keys,slug):
 names={'c3':'C3    上轮写实基准','d':'D    上轮动作基准','locked':'物理底片    左侧损伤锁定','pulse':'第一版    稀疏写实引导','shell':'第二版    分区结构引导','ratchet':'本轮样片    H3 与碎玻璃合成','bind':'第三版    碰撞区约束','reprise':'第四版    C3 首帧与扩大约束','street':'第五版    可滑移路墩与局部引导','final':'第七版    外板保持与车顶独立响应','rigid':'物理底片    外板保持与路墩侧移','match':'第六版    统一首尾与中间轨迹','curb':'物理底片    右轮推移路墩'}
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
  if i in (0,30,48):cv2.imwrite(str(ev/(slug+f'-{i:02}.jpg')),sheet,[cv2.IMWRITE_JPEG_QUALITY,92])
  writer.stdin.write(sheet.tobytes())
 writer.stdin.close()
 assert writer.wait()==0
 for v in videos:assert next(v,None) is None
def audit(keys,mask):
 ids=np.load(mask)['ids']
 assert ids.shape==(96,624,1344)
 stats={}
 for k in keys:
  table=[];still=0;last=None
  for i,im in enumerate(read(media(k))):
   grey=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
   edge=cv2.Canny(cv2.GaussianBlur(grey,(5,5),1),25,65)
   nearby=cv2.dilate(edge,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))>0
   row=[]
   for label in (3,4):
    m=(ids[i]==label).astype(np.uint8)
    boundary=m>cv2.erode(m,np.ones((3,3),np.uint8))
    row.append(nearby[boundary].mean())
   row.append((im.max(axis=2).astype(float)-im.min(axis=2))[np.isin(ids[i],[1,2,3,4])].mean())
   table.append(row)
   if last is not None and np.array_equal(grey,last):still+=1
   last=grey
  stats[k]=dict(zip(['vault_edge_4px','police_edge_4px','chroma_span_8bit'],np.round(np.mean(table,axis=0),4).tolist()))
  stats[k].update(identical_pairs=still,sha256=hashlib.sha256(media(k).read_bytes()).hexdigest())
  np.savetxt(ev/(k+'.csv'),table,fmt='%.5f',delimiter=',',header='vault_edge_4px,police_edge_4px,chroma_span_8bit',comments='')
  print(k,list(stats[k].values())[:4],flush=True)
 (ev/'audit.json').write_text(json.dumps(stats,indent=2)+'\n')
if __name__=='__main__':
 if sys.argv[1]=='audit':audit(sys.argv[3:],sys.argv[2])
 else:compare(sys.argv[2:],sys.argv[1])

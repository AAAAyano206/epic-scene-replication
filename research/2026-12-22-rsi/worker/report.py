"""Create honest, label-aligned comparisons and a fourfold projection of each real take."""
import cv2 as cv,subprocess as sp,numpy as np,json,sys,hashlib,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
def video(folder,key):
 if key in ('g1/b','g2/g20s','g3/g30s'):
  stage,name=key.split('/')
  return D/stage/'outputs'/(name+'.mp4')
 if key=='coherent':return D.parent/'2026-12-22-keelson/outputs/coherent.mp4'
 if key=='light':return D.parent/'2026-12-22-negative/outputs/final.mp4'
 return folder/'outputs'/(key+'.mp4')
def slate(label,w,h,highlight):
 im=Image.new('RGB',(w,h),'#10161a');draw=ImageDraw.Draw(im)
 font=ImageFont.truetype(os.getenv('FONT','/System/Library/Fonts/STHeiti Medium.ttc'),22)
 draw.text((14,7),label,fill='#ffd294' if highlight else '#f3f8ff',font=font)
 return np.array(im)[:,:,::-1]
def compare(folder,keys,labels,name):
 readers=[cv.VideoCapture(str(video(folder,k))) for k in keys]
 assert len(readers)==len(labels)==4
 strips=[slate(s,768,42,i%2==1) for i,s in enumerate(labels)]
 dest=folder/'outputs'/(name+'.mp4')
 cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-s','1536x796','-r','24','-pix_fmt','bgr24','-i','-','-an','-threads','2','-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)]
 proc=sp.Popen(cmd,stdin=sp.PIPE)
 for i in range(96):
  grid=[]
  for cap,header in zip(readers,strips):
   ok,img=cap.read();assert ok
   view=np.vstack([header,cv.resize(img,(768,356),interpolation=cv.INTER_AREA)])
   cv.putText(view,'F%02d   %.3fs'%(i,i/24),(620,28),0,.53,(198,224,232),1,cv.LINE_AA)
   grid.append(view)
  frame=np.vstack([np.hstack(grid[:2]),np.hstack(grid[2:])]);proc.stdin.write(frame.tobytes())
  if i in [20,40,44,65]:cv.imwrite(str(folder/'evidence'/(name+f'-{i}.jpg')),frame,[cv.IMWRITE_JPEG_QUALITY,91])
 proc.stdin.close();assert not proc.wait()
 for cap in readers:cap.release()
def slow(path):
 dest=path.parent/(path.stem+'-slow.mp4')
 sp.run(['ffmpeg','-loglevel','error','-y','-threads','2','-i',str(path),'-vf','setpts=4*PTS','-r','6','-an','-c:v','libx264','-pix_fmt','yuv420p','-threads','2','-crf','14','-movflags','+faststart',str(dest)],check=True)
if __name__=='__main__':
 folder=D/sys.argv[1]
 if sys.argv[2]=='slow':slow(video(folder,sys.argv[3]))
 elif sys.argv[2]=='screen':
  compare(folder,['ref','a','b','c'],['父版 · Coherent 复跑','A · 后围整体绑定','B · 载荷与姿态反馈','C · 分区旧伤记忆'],'screen')
 elif sys.argv[2]=='pairs':
  for n in range(json.loads((folder/'repeat.json').read_text())['pairs']):compare(folder,['light','coherent','p'+str(n),'s'+str(n)],['Light · 外观','Coherent · 上轮','父版 · 留出种子 '+str(n+1),'新方案 · 同一种子'],'pair-'+str(n))
 elif sys.argv[2]=='policies':
  t=sys.argv[1]; choices=json.loads((folder/'choices.json').read_text())
  keys=sorted(choices)
  modes=dict(held='原版',rear='后围',load='载荷',damage='旧伤')
  labels=[('父策略' if k.endswith('p') else '子策略')+' · '+modes[choices[k]['mode']]+' · 条件 '+str(1+int(k[2])) for k in keys]
  compare(folder,keys,labels,'comparison')
 elif sys.argv[2]=='overview':
  assert folder.name=='g3'
  compare(folder,['light','g1/b','g2/g20s','g3/g30s'],
          ['Light · 外观基准','G1 · 载荷反馈','G2 · 偏暗参考','G3 · 接触引导提前一帧'],'overview')
  slow(video(folder,'overview'))

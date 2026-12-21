"""Grade and conform only continuous native 24 fps source ranges. Render dialogue as short open captions."""
from sequence import *
import subprocess as sp,hashlib,os
import cv2 as cv,numpy as np
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(B/'edit'))
from rig import repair
from grade import fix
from steady import render
cv.setNumThreads(1)
W,H=1344,624
O=D/'outputs';E=D/'evidence'
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def capture(p):
 cap=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 assert cap.isOpened() and abs(cap.get(5)-24)<.01,p
 return cap
def read(r):
 cap=capture(path(r));a=r['first'];b=r['end']
 assert b<=cap.get(7),(r,cap.get(7))
 if a:cap.set(1,a)
 motion=json.loads((D/'edit/camera.json').read_text()).get(r['key'])
 if motion:assert motion['first']==a and motion['clip']==r['clip'] and len(motion['xy'])==b-a
 lut=np.clip(255*(.986*(np.arange(256)/255)**(2**(-r['ev']*.64))+.007)+.5,0,255).astype('uint8')
 if r['key']=='bait':
  from door import match
  other=capture(PREV/'takes/secure.mp4')
 if r['key'] in ('split','sign') or r['clip']=='curb':
  from door import steel,loadface
  donor=capture(PREV/'takes/secure.mp4')
  plate=steel(donor.read()[1]);donor.release()
 if r['key']=='free':
  import tethers
  cfg=json.loads((D/'edit/track.json').read_text())
  assert cfg['source']==r['clip'] and cfg['first']==a
  cache=tethers.state(cfg,b-a)
 for i in range(a,b):
  ok,p=cap.read();assert ok and p.shape[:2]==(768,1344),(r['key'],i)
  if r['key']=='bait':
   ok,plate=other.read();assert ok
   p=match(p,plate,i)
  if r['key'] in ('split','sign'):p=loadface(p,plate,r['key'],i)
  if r['clip']=='curb':
   from contact import damage,front,road
   p=damage(front(road(p,i),plate,i),i)
  if r['clip']=='aerial':
   if i==a:
    from span import build
    bridge=build(p)
   p=bridge(p,i)
  if r['key']=='free':p=tethers.apply(p,cache,i-a,cfg)
  if motion:p=render(p,motion['xy'][i-a])
  if r['flip']:p=cv.flip(p,1)
  p=fix(r['key'],repair(r['clip'],i,p),i)
  if r['zoom']==1:im=p[r['top']:r['top']+H]
  else:
   w,h=round(W/r['zoom']),round(H/r['zoom'])
   l,t=min(max(0,r['cx']-w//2),1344-w),min(max(0,r['cy']-h//2),768-h)
   im=cv.resize(p[t:t+h,l:l+w],(W,H),interpolation=cv.INTER_LANCZOS4)
  im=cv.LUT(im,lut);s=r['sat']
  im=cv.addWeighted(im,s,cv.cvtColor(cv.cvtColor(im,cv.COLOR_BGR2GRAY),cv.COLOR_GRAY2BGR),1-s,0)
  yield im
 if r['key']=='bait':other.release()
 cap.release()
def title(text):
 canvas=Image.new('L',(W,76));dr=ImageDraw.Draw(canvas)
 font=ImageFont.truetype(os.getenv('CJK_FONT','/System/Library/Fonts/STHeiti Medium.ttc'),35)
 dr.text((W//2,34),text,font=font,anchor='mm',fill=255)
 fg=np.asarray(canvas)
 edge=cv.dilate(fg,cv.getStructuringElement(cv.MORPH_ELLIPSE,(5,5)))
 blur=cv.GaussianBlur(edge,(19,19),4)
 alpha=np.maximum(edge*.82,blur*.88)/255
 return alpha.astype('f')[:,:,None],fg.astype('f')[:,:,None]*.945
def make():
 n=rows()[-1]['last'];assert n>=1440
 caps={};stamp=[]
 def time(i):
  t=round(i*1000/24);return f'{t//3600000:02}:{t//60000%60:02}:{t//1000%60:02},{t%1000:03}'
 dialogue=cues()
 for j,c in enumerate(dialogue):
  lo=c['start']+1;hi=min(max(lo+28,c['end']+5),dialogue[j+1]['start']-2 if j+1<len(dialogue)else n)
  stamp.append(f"{j+1}\n{time(lo)} --> {time(hi)}\n{c['subtitle']}\n")
  unit=title(c['subtitle'])
  for i in range(lo,hi):caps[i]=unit
 (D/'radio/subtitles.srt').write_text('\n'.join(stamp))
 opts=['ffmpeg','-nostdin','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','pipe:0','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-crf','15','-threads','3','-preset','fast','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',str(Q/'picture.mp4')]
 with sp.Popen(opts,stdin=sp.PIPE)as enc:
  i=0
  for r in rows():
   print(i,r['key'],flush=True)
   for im in read(r):
    if i in caps:
     a,b=caps[i];im[-95:-19]=np.clip(im[-95:-19]*(1-a)+b,0,255).astype('uint8')
    if i>=n-16:im=cv.convertScaleAbs(im,alpha=np.sin((n-1-i)*np.pi/32)**2)
    enc.stdin.write(im.tobytes());i+=1
  enc.stdin.close();assert enc.wait()==0 and n==i
def mux():
 for name,opts in [('tandem',['-c:v','copy']),('screen',['-vf','scale=1008:468:flags=lanczos','-c:v','libx264','-threads','3','-crf','21'])]:
  sp.run(['ffmpeg','-y','-nostdin','-v','error','-threads','2','-filter_threads','1','-i',Q/'picture.mp4','-i',Q/'final.wav','-map','0:v:0','-map','1:a:0',*opts,'-c:a','aac','-ar','48000','-b:a','256k','-metadata','title=双索 · 放行（连续镜头版）','-movflags','+faststart',O/(name+'.mp4')],check=True)
def audit():
 n=rows()[-1]['last'];files={}
 for p in sorted(set([*(D/'stills').glob('*.png'),*(D/'takes').glob('*.mp4'),*O.glob('*.mp4'),*(path(r) for r in rows())])):
  info=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,avg_frame_rate,duration,nb_frames,sample_rate,channels','-of','json',p]))
  files[str(p.relative_to(D.parent))]=entry=dict(sha256=sha(p),streams=info['streams'])
  if p.parent!=O:continue
  v,a=entry['streams'];assert int(v['nb_frames'])==n and abs(float(a['duration'])-n/24)<.025
  cap=capture(p);unique=set();pics=[];times=set()
  for r in rows():times.update(np.linspace(r['start'],r['last']-1,4).round().astype(int))
  for i in range(n):
   ok,im=cap.read();assert ok
   unique.add(hashlib.sha256(im).digest())
   if i in times and p.stem=='tandem':
    im=cv.resize(im,(300,139),interpolation=cv.INTER_AREA)
    for w,col in [(3,(0,0,0)),(1,(200,245,255))]:cv.putText(im,str(i),(7,17),0,.45,col,w,cv.LINE_AA)
    pics.append(im)
  assert not cap.read()[0];cap.release();entry['unique_frames']=len(unique)
  print(p.name,n,len(unique))
  for k in range(0,len(pics),24):
   page=np.vstack([np.hstack(pics[i:i+4])for i in range(k,min(k+24,len(pics)),4)])
   cv.imwrite(str(E/f'proof-{k//24+1}.jpg'),page,[cv.IMWRITE_JPEG_QUALITY,93])
 (E/'media.json').write_text(json.dumps(files,indent=1)+'\n')
if __name__=='__main__':
 for cmd in sys.argv[1:]:{'picture':make,'mux':mux,'audit':audit}[cmd]()

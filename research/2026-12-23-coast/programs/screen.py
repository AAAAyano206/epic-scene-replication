"""Synchronous before/after dailies, no interpolation. Validate presentation timing and decoded content."""
from pathlib import Path
import cv2 as cv, numpy as np, subprocess as sp, json,hashlib,os,sys
from PIL import Image, ImageDraw,ImageFont
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
O=D/'outputs'
E=D/'evidence'
src=D.parent/'2026-12-22-stanchion/retake/outputs/coupled.mp4'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def label(t,color):
 canvas=Image.new('RGB',(1176,46),'#0e141b')
 pen=ImageDraw.Draw(canvas)
 font=ImageFont.truetype(os.environ.get('FONT','/System/Library/Fonts/STHeiti Medium.ttc'),23)
 pen.rectangle((18,13,22,33),fill=color)
 pen.text((36,23),t,font=font,fill='#eff3f8',anchor='lm')
 return np.ascontiguousarray(np.asarray(canvas)[:,:,::-1])
def compare(n):
 a,b=[cv.VideoCapture(str(k)) for k in (src,O/(n+'.mp4'))]
 assert all(q.isOpened() and q.get(7)==96 for q in [a,b])
 h1=label('D2    /    上一版','#8b9eaf')
 h2=label('COAST    /    '+('滑行运动引导' if n=='guide' else '滑行返工  ·  H3'),'#53ddaf')
 proc=sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-s','1176x1184','-pix_fmt','bgr24','-r','24','-i','-','-an','-c:v','libx264','-crf','15','-threads','3','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(O/'comparison.mp4')],stdin=sp.PIPE)
 for idx in range(96):
  clips=[cv.resize(p.read()[1],(1176,546),interpolation=cv.INTER_AREA) for p in [a,b]]
  frame=np.vstack([h1,clips[0],h2,clips[1]])
  for y in [31,623]:cv.putText(frame,'F%02d   /   %.3f s'%(idx,idx/24),(959,y),0,.65,(168,192,204),1,cv.LINE_AA)
  proc.stdin.write(frame.tobytes())
  if idx in (50,72,95):cv.imwrite(str(E/('pair-%02d.jpg'%idx)),frame)
 a.release();b.release();proc.stdin.close();assert proc.wait()==0
def slow(n):
 sp.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(O/(n+'.mp4')),'-an','-c:v','copy','-bsf:v','setts=pts=4*PTS:dts=4*DTS:duration=4*DURATION','-movflags','+faststart',str(O/(n+'-slow.mp4'))],check=True)
def inspect(p):
 probe=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,width,height,nb_frames,avg_frame_rate,duration','-of','json',str(p)]))['streams']
 assert len(probe)==1 and probe[0]['codec_type']=='video'
 info=probe[0];n=0;digest=hashlib.sha256();prev=None;diff=[]
 cap=cv.VideoCapture(str(p))
 while True:
  ok,im=cap.read()
  if not ok:break
  digest.update(im);n+=1
  if prev is not None:diff.append(round(float(cv.absdiff(prev,im).mean()),4))
  prev=im
 cap.release()
 assert int(info['nb_frames'])==n==(107 if p.parent.name=='takes' else 96)
 if n==96:
  fps=6 if 'slow' in p.stem else 24
  assert info['avg_frame_rate']==str(fps)+'/1' and abs(float(info['duration'])-96/fps)<1e-4
 return dict(sha256=sha(p),decoded=digest.hexdigest(),bytes=p.stat().st_size,mean_abs_difference=diff,**info)
if __name__=='__main__':
 name=sys.argv[1];compare(name)
 for n in [name,'comparison']:slow(n)
 media={str(p.relative_to(D)):inspect(p) for p in D.rglob('*.mp4')}
 for n in [name,'comparison']:
  assert media['outputs/'+n+'.mp4']['decoded']==media['outputs/'+n+'-slow.mp4']['decoded']
 (E/'media.json').write_text(json.dumps(media,indent=1)+'\n')
 print('checked',len(media))

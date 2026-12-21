"""Crosshaul's 24 fps edit, with individual grades, continuous source frames and no retiming."""
from pathlib import Path
import numpy as np, cv2 as cv, json, csv, subprocess as sp,sys,hashlib
D=Path(__file__).resolve().parents[1]
Q=D.parents[1]/'.runtime/recut'
O=D/'outputs';E=D/'evidence'
W,H,FPS=1344,624,24
cv.setNumThreads(1)
def run(*args):sp.run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-y','-threads','2','-filter_threads','1',*map(str,args)],check=True)
def sha(p):
 with p.open('rb')as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def capture(p):
 cap=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2]);assert cap.isOpened(),p
 return cap
def shots():
 with (D/'edit/cut.tsv').open()as fp:rows=list(csv.DictReader(fp,delimiter='\t'))
 n=0;seen={}
 for row in rows:
  a,b=map(int,(row['in'],row['out']));name=row['clip'];ids=set(range(a,b))
  assert b>a and a>=0 and not ids&seen.get(name,set()),row
  seen.setdefault(name,set()).update(ids)
  row.update(start=n,until=n+b-a);n+=b-a
 return rows
def read(row):
 name=row['clip'];a,b=map(int,(row['in'],row['out']))
 top=int(row['top']);ev,temp,sat=map(float,(row['ev'],row['temp'],row['sat']))
 cap=capture(D/'takes'/(name+'.mp4'));assert b<=int(cap.get(7))and abs(cap.get(5)-24)<.01
 lut=np.arange(256)[:,None]/255
 lut=np.clip((lut**(2**(-ev*.56))*np.array([1-temp,1,1+temp])[None,:]*.983+.008)*255+.5,0,255).astype('uint8')[None,:,:]
 if a:cap.set(cv.CAP_PROP_POS_FRAMES,a)
 for ix in range(a,b):
  ok,p=cap.read();assert ok,(name,ix)
  if p.shape[1]!=W:p=cv.resize(p,(W,round(p.shape[0]*W/p.shape[1])),interpolation=cv.INTER_LANCZOS4)
  assert top>=0 and top+H<=p.shape[0]
  if int(row['mirror']):p=cv.flip(p,1)
  from rig import repair
  p=repair(name,ix,p)
  im=cv.LUT(p[top:top+H],lut)
  if name=='cutpost':
   # Use the bank door and sign, excluding two inconsistent peripheral traffic lanes.
   im=cv.resize(im[144:612,168:1176],(W,H),interpolation=cv.INTER_LANCZOS4)
  if sat!=1:
   grey=cv.cvtColor(cv.cvtColor(im,cv.COLOR_BGR2GRAY),cv.COLOR_GRAY2BGR)
   im=cv.addWeighted(im,sat,grey,1-sat,0)
  yield im
 cap.release()
def film():
 rows=shots()
 (E/'cut.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1)+'\n')
 n=rows[-1]['until'];assert n==1536,n
 args=['ffmpeg','-y','-loglevel','error','-nostdin','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','pipe:0','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-threads','3','-crf','15','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','faststart',str(Q/'picture.mp4')]
 with sp.Popen(args,stdin=sp.PIPE)as enc:
  k=0
  for row in rows:
   for pic in read(row):
    if n-k<=14:pic=cv.convertScaleAbs(pic,alpha=np.sin((n-k)*np.pi/30)**2)
    enc.stdin.write(pic.tobytes());k+=1
  enc.stdin.close();assert enc.wait()==0 and k==n
def mux():
 for name,options in [('crosshaul-recut',['-c:v','copy']),('screen',['-vf','scale=1008:468:flags=lanczos','-c:v','libx264','-threads','3','-crf','21'])]:
  run('-i',Q/'picture.mp4','-i',Q/'sound/mix.wav','-map','0:v:0','-map','1:a:0',*options,'-ar',48000,'-c:a','aac','-b:a','256k','-movflags','+faststart','-metadata','title=双索 · 中间那条路',O/(name+'.mp4'))
def audit():
 catalog={}
 for p in sorted([*(D/'stills').glob('*.png'),*(D/'takes').glob('*.mp4'),*O.glob('*.mp4')]):
  meta=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name,avg_frame_rate,width,height,nb_frames,duration,channels,sample_rate','-of','json',str(p)]))
  catalog[str(p.relative_to(D))]=dict(sha256=sha(p),streams=meta['streams'])
 report={}
 for p in O.glob('*.mp4'):
  cap=capture(p);seen=set();sheets=[];panels=[]
  rows=shots();samples=[]
  for r in rows:
   t=r['start'];last=r['until']-1
   samples.extend([t,t+(last-t)//3,t+2*(last-t)//3,last])
  for i in range(1536):
   ok,img=cap.read();assert ok
   seen.add(hashlib.sha256(img).hexdigest())
   if i in samples and p.stem=='crosshaul-recut':
    a=cv.resize(img,(301,140),interpolation=cv.INTER_AREA)
    cv.putText(a,str(i),(6,16),0,.45,(0,0,0),3,cv.LINE_AA);cv.putText(a,str(i),(6,16),0,.45,(209,242,244),1,cv.LINE_AA)
    panels.append(a)
  assert not cap.read()[0];cap.release()
  if panels:
   assert len(panels)==4*len(rows)
   for i in range(0,len(panels),24):
    page=np.vstack([np.hstack(panels[j:j+4])for j in range(i,min(i+24,len(panels)),4)])
    cv.imwrite(str(E/f'board-{i//24+1}.jpg'),page,[cv.IMWRITE_JPEG_QUALITY,92])
  v,a=catalog['outputs/'+p.name]['streams']
  assert v['avg_frame_rate']=='24/1' and abs(float(a['duration'])-64)<.03 and v['nb_frames']=='1536'
  report[p.name]=dict(unique_decoded_frames=len(seen),frames=1536)
  print(p.name,len(seen))
 (E/'media.json').write_text(json.dumps(dict(validation=report,assets=catalog),indent=1)+'\n')
if __name__=='__main__':
 for op in sys.argv[1:]:{'picture':film,'mux':mux,'audit':audit}[op]()

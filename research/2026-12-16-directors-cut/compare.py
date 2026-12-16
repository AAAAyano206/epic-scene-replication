"""Match every V6 display frame in the eleven excerpts to its actual input, before the final crop."""
from pathlib import Path
import subprocess as sp,json,cv2,numpy as np,csv,time,bisect,hashlib
from PIL import Image,ImageDraw,ImageFont
B=Path(__file__).resolve().parent;R=B.parents[1];D=B.parent/'2026-12-16-pickup';O=B/'outputs';O.mkdir(exist_ok=True)
rows=json.loads((D/'edit.json').read_text()); starts=[r['at'] for r in rows]; film=D/'outputs/pickup-screen.mp4'
cases=list(csv.DictReader((B/'issues.tsv').open(),delimiter='\t'))
cuts=[(starts[int(v['first'])-1],starts[int(v['last'])]) for v in cases]
logs=[];tm=time.monotonic();cv2.setNumThreads(1)
def video(p):return cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
def fit(a,w,h):
 y,x=a.shape[:2];s=min(w/x,h/y);u,v=round(x*s),round(y*s)
 c=np.zeros((h,w,3),np.uint8);t=(h-v)//2;l=(w-u)//2
 c[t:t+v,l:l+u]=cv2.resize(a,(u,v),interpolation=cv2.INTER_AREA);return c
def font(d,b=0):return ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',d,index=b)
def header(i,e,n,r):
 a=Image.new('RGB',(1000,1160),'#10151d');g=ImageDraw.Draw(a)
 def label(x,y,t,sz,c='#eef3fa',b=0):g.text((x,y),t,font=font(sz,b),fill=c,anchor='lt')
 label(20,21,f"{i:02}  /  11    {e['time']}",23,'#ffbd65',1);label(253,15,e['title'],32,b=1)
 label(20,68,f"入剪素材     #{n:03}     {r['take']}",19,'#c9d1df');label(628,68,"按放映帧对齐    ·    保留完整画幅",18,'#abb7c6')
 label(20,588,'第六版      放映画面与原声',19,'#8fe1d3');label(563,588,f"源片 {r['count']:3} 帧   →   放映 {r['frames']:3} 帧      {r['count']/r['frames']:.2f} ×",19)
 label(20,1114,e['seen'],21,'#ffce8b');assert g.textlength(e['seen'],font=font(21))<960
 return cv2.cvtColor(np.array(a),cv2.COLOR_RGB2BGR)
def tc(f):return f'{f//1440:02}:{(f//24)%60:02}:{f%24:02}'
filt=';'.join(f'[1:a]atrim=start_sample={a*2000}:end_sample={b*2000},asetpts=PTS-STARTPTS,afade=t=in:d=0.018,afade=t=out:st={(b-a)/24-.018:.5f}:d=0.018[a{i}]' for i,(a,b) in enumerate(cuts))+';'+''.join(f'[a{i}]' for i in range(len(cuts)))+f'concat=n={len(cuts)}:v=0:a=1[out]'
out=O/'eleven-cuts.mp4'
proc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-s','1000x1160','-pix_fmt','bgr24','-r','24','-i','-','-i',str(film),'-filter_complex',filt,'-map','0:v','-map','[out]','-c:v','libx264','-threads','3','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',str(out)],stdin=sp.PIPE)
final=video(film);total=0
try:
 for i,((a,b),e) in enumerate(zip(cuts,cases),1):
  print(i,tc(total),a,b,flush=True);logs.append(dict(issue=e['time'],start=total,first=a,end=b));final.set(cv2.CAP_PROP_POS_FRAMES,a)
  for j in range(int(e['first'])-1,int(e['last'])):
   r=rows[j];base=header(i,e,j+1,r);src=video(R/r['source']);read=-1
   for k in range(r['frames']):
    dest=r['first']+((2*k+1)*r['count'])//(2*r['frames'])
    while read<dest:assert src.grab();read+=1
    yes,u=src.retrieve();ok,l=final.read();assert yes and ok
    canvas=base.copy();canvas[104:554,20:980]=fit(u,960,450);canvas[632:1082,20:980]=fit(l,960,450)
    for y,txt in ((104,f'SRC   {dest:03}'),(632,tc(r['at']+k))):
     cv2.rectangle(canvas,(20,y),(161,y+31),(22,24,26),-1);cv2.putText(canvas,txt,(29,y+22),cv2.FONT_HERSHEY_SIMPLEX,.62,(221,237,253),1,16)
    proc.stdin.write(canvas.tobytes());total+=1
   src.release()
finally:
 final.release();proc.stdin.close();assert proc.wait()==0
assert total==sum(b-a for a,b in cuts)
with out.open('rb') as fp:digest=hashlib.file_digest(fp,'sha256').hexdigest()
(B/'evidence/comparison.json').write_text(json.dumps(dict(wall=round(time.monotonic()-tm,2),frames=total,sha256=digest,windows=logs),indent=2))

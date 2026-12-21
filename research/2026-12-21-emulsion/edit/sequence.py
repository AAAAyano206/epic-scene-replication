"""Every range is [first, past-last) at 24 frames per second. No speed ramps."""
from pathlib import Path
import csv,sys,json
D=Path(__file__).resolve().parents[1];B=D.parent/'2026-12-21-crosshaul-recut';X=D.parent/'2026-12-17-crosshaul';Q=D.parents[1]/'.runtime/emulsion'
PREV=D.parent/'2026-12-21-deadline'
T=D.parent/'2026-12-21-tandem'
REC=D.parent/'2026-12-21-recoil'
sets={'emulsion':D,'tandem':T,'new':PREV,'chase':B,'pilot':X}
def rows():
 out=[];n=0;seen=set()
 for l in (D/'edit/cuts.tsv').read_text().splitlines()[1:]:
  key,source,clip,first,end,top,zoom,cx,cy,ev,sat,flip,shot,desc=l.split('\t')
  a,b=map(int,(first,end));assert 0<=a<b
  assert not any((source,clip,i) in seen for i in range(a,b))
  seen.update((source,clip,i)for i in range(a,b))
  out.append(dict(key=key,source=source,clip=clip,first=a,end=b,start=n,last=n+b-a,top=int(top),zoom=float(zoom),cx=int(cx),cy=int(cy),ev=float(ev),sat=float(sat),flip=int(flip),ref=shot,desc=desc))
  n+=b-a
 return out
def path(r):
 if r['source']=='emulsion':return D/'outputs/impact-120.mp4'
 return sets[r['source']]/'takes'/(r['clip']+'.mp4')
def cues():
 out=[]
 for i in (D/'edit/cues.tsv').read_text().splitlines()[1:]:
  num,key,offset,subtitle=i.split('\t')
  f=PREV/'radio/audio'/f'r{num}.json'
  m=json.loads(f.read_text());a=frame(key)+int(offset);b=a+round(24*m['seconds'])
  out.append(dict(id=m['id'],role=m['role'],start=a,end=b,subtitle=subtitle,spoken=m['spoken']))
 return out
def frame(key):return next(r['start']for r in rows() if r['key']==key)
if __name__=='__main__':
 for r in rows():print(r['key'],round(r['start']/24,2),round(r['last']/24,2))
 if (D/'edit/cues.tsv').exists():
  prev=0
  for c in cues():
   if c['start']<prev+3:print('check gap',c['id'],c['start']-prev)
   prev=c['end']

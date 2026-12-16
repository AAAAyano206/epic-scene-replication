"""Check source integrity, cue order, timings, selected cut matches and local links."""
from pathlib import Path
import json,hashlib,re,subprocess as sp,csv,cv2,numpy as np,collections,time
B=Path(__file__).resolve().parent;R=B.parents[1];D=B.parent/'2026-12-16-pickup';O=B/'outputs'
start=time.monotonic();cv2.setNumThreads(1)
def read(p):return json.loads(p.read_text())
def digest(p):
 with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def probe(p):
 data=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,codec_name,nb_frames,r_frame_rate,width,height,duration,sample_rate,channels','-of','json',p]))
 vid,aud=data['streams']
 assert vid['r_frame_rate']=='24/1' and abs(float(vid['duration'])-float(aud['duration']))<.025 and aud['sample_rate']=='48000' and aud['channels']==2
 sp.run(['ffmpeg','-v','error','-xerror','-threads','2','-i',p,'-f','null','-'],check=True)
 return dict(video=vid,audio=aud,sha256=digest(p))
film=D/'outputs/pickup-screen.mp4';proof=O/'eleven-cuts.mp4';comp=read(B/'evidence/comparison.json');base=probe(film);ab=probe(proof)
assert base['sha256']==read(D/'logs/release.json')['release']['sha256'] and ab['sha256']==comp['sha256']
data=json.loads((O/'data.js').read_text().split('=',1)[1].strip().removesuffix(';'))
assert int(base['video']['nb_frames'])==7200 and int(ab['video']['nb_frames'])==comp['frames']==2126
assert len(comp['windows'])==len(data['issues'])==11
conditions=collections.Counter();frames=read(B/'evidence/frames.json');observed=0
for name,v in data['sources'].items():
 assert digest(R/name)==v['output_sha256']
 for ref in v['conditions']:
  assert digest(R/ref['path'])==ref['sha256'];conditions[ref['role']]+=1
 for rec in v['links']:assert (R/rec['path']).is_file(),rec
 assert (R/v['origin']).is_file()
for i,(r,triple) in enumerate(zip(data['rows'],frames,strict=True)):
 assert r['n']==i+1 and r['at']==observed and triple==[observed,observed+r['frames']//2,observed+r['frames']-1]
 assert cv2.imread(str(O/f'frames/{i+1:03}.jpg')).shape==(225,1440,3)
 observed+=r['frames']
assert observed==7200
for d in data['voices']:assert (B/d['file']).is_file()
def video(p):return cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
def fetch(v,i):
 v.set(cv2.CAP_PROP_POS_FRAMES,i);ok,img=v.read();assert ok;return img
def fit(img):
 y,x=img.shape[:2];s=min(960/x,450/y);u,v=round(x*s),round(y*s)
 out=np.zeros((450,960,3),np.uint8);t=(450-v)//2;l=(960-u)//2
 out[t:t+v,l:l+u]=cv2.resize(img,(u,v),interpolation=cv2.INTER_AREA);return out
def err(v,j):return round(float(cv2.absdiff(v[36:],j[36:]).mean()),3)
master=video(film);match=video(proof);evidence=[];offset=0
for cut,p in zip(comp['windows'],data['issues'],strict=True):
 assert p['at']==cut['first'] and p['end']==cut['end'] and cut['start']==offset
 offset+=p['end']-p['at'];r=data['rows'][p['key']-1]
 f=r['at']+r['frames']//2;si=r['first']+(2*(f-r['at'])+1)*r['count']//(r['frames']*2)
 ref=video(R/r['source']);sample=fetch(match,cut['start']+f-cut['first']);src=err(fit(fetch(ref,si)),sample[104:554,20:980]);dest=err(fit(fetch(master,f)),sample[632:1082,20:980]);ref.release()
 assert max(src,dest)<9,(p['time'],src,dest)
 evidence.append([p['time'],f,si,src,dest])
assert offset==2126
master.release();match.release()
mdlinks=0
for md in B.glob('*.md'):
 for path in re.findall(r'\]\(([^)\n]+)\)',md.read_text()):
  if not path.startswith('http'):
   assert (B/path.partition('#')[0]).exists(),(md.name,path)
   mdlinks+=1
cues=re.findall(r'^\| (\d\d):(\d\d)–(\d\d):(\d\d) \|', (B/'next.md').read_text(), re.M)
clock=0
for a,b,c,d in cues:
 assert int(a)*60+int(b)==clock
 clock=int(c)*60+int(d)
assert clock==300
result=dict(original=base,comparison=ab,sample_columns=['feedback','v6_frame','source_frame','top_mean_pixel_error','bottom_mean_pixel_error'],samples=evidence,covered_frames=observed,source_count=len(data['sources']),conditions=dict(conditions),dialogue=len(data['voices']),local_md_links=mdlinks,draft_intervals=len(cues),draft_duration=clock,seconds=round(time.monotonic()-start,2))
(B/'evidence/check.json').write_text(json.dumps(result,indent=2)+'\n')
print(result['seconds'],mdlinks,len(cues),conditions,max(max(v[-2:])for v in evidence))

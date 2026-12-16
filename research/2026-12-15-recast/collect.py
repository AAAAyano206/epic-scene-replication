"""Ingest only successful H3 receipts and local WAVs with matching content digests."""
import hashlib,json,shutil,subprocess as sp,csv
from pathlib import Path
b=Path(__file__).resolve().parent
u=b.parents[1]/'.runtime/recast'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def save(f,x):f.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def put(src,dest,h):
 assert sha(src)==h
 if not dest.exists():shutil.copyfile(src,dest)
 assert sha(dest)==h
def timings(lines):
 running={}
 for l in lines:
  if len(l.split())!=4:continue
  n,k,t,r=l.split()
  if r=='start':running[n]=(int(k),int(t));continue
  assert (int(k),int(t))>=running[n] and running[n][0]==int(k)
  yield n,dict(seed=int(k),start=running[n][1],seconds=int(t)-running[n][1],sha256=r)
frames=b/'outputs/frames';takes=b/'outputs/takes';pr=b/'prompts';logs=b/'logs';images=[];videos=[]
for n,info in timings((u/'final-still.out').read_text().splitlines()):
 put(u/(n+'.png'),frames/(n+'.png'),info['sha256'])
 images.append(dict(name=n,model='MiniMaxAI/MiniMax-H3-Image',size=[1344,768],prompt_sha256=sha(pr/(n+'-image.txt')),**info))
assert len(images)==9
for f in sorted(u.glob('*.motion')):
 for n,info in timings(f.read_text().splitlines()):
  video=takes/(n+'.mp4');put(u/(n+'.mp4'),video,info['sha256'])
  s=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,r_frame_rate,width,height,duration,nb_frames','-of','json',video]))['streams'][0]
  assert [s['width'],s['height'],s['r_frame_rate']]==[1344,768,'24/1']
  ref=frames/(('fork' if n=='split' else n)+'.png')
  id0=(u/(n+'.receipt')).read_text().splitlines()[0].split()[-1]
  assert len(id0)==36
  videos.append(dict(name=n,model='MiniMaxAI/MiniMax-H3',mode='fl2va',steps=4,job=id0,stream=s,first_frame=ref.name,image_sha256=sha(ref),prompt_sha256=sha(pr/(n+'.txt')),**info))
assert len(set(x['job'] for x in videos))==len(videos)
save(logs/'camera.json',dict(images=images,videos=videos))
lines=[]
for name in ['audition','performances','retakes','second','radio','reset']:
 for f in sorted((u/name).glob('*.json')):
  rec=json.loads(f.read_text())
  assert sha(f.with_suffix('.wav'))==rec['sha256']
  lines.append(dict(stage=name,**rec))
save(logs/'sessions.json',lines)
print('received',len(images),len(videos),len(lines),sum(v['seconds'] for v in videos),sum(v['seconds'] for v in images),sum(v['seconds'] for v in lines))

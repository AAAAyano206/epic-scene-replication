"""Verify release provenance, 207-frame native/slow pairing and dialogue lock."""
from pathlib import Path
import csv, json, hashlib
import cv2
import numpy as np
cv2.setNumThreads(1)
b=Path(__file__).resolve().parent
root=b.parents[1]
def load(f):
    return json.loads((b/f).read_text())
def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def check(path,expected):
    actual=sha(path)
    assert actual==expected, path
    return actual
finish=load('logs/finish.json')
review=load('logs/iv-review.json')
sound=load('sound/report.json')
conform=load('logs/conform.json')
assert finish['screen']['sha256']==review['sha256']
assert finish['audio']['sha256']==sound['mix']['sha256']
for k in ('edit','dialogue','audio'):
    check(root/finish[k]['path'],finish[k]['sha256'])
for name in ('master','screen'):
    f=finish[name]
    assert f['frames']==review['decoded']==7200 and f['audio_seconds']==f['seconds']==300
    check(b/'outputs'/('second-track'+('-screen' if name=='screen' else '')+'.mp4'),f['sha256'])
for shot in ('prologue','tunnel','impact-scene','exit'):
    f=load('logs/'+shot+'.json')
    check(b/'outputs'/(shot+'.mp4'),f['sha256'])
with (b/'captions.tsv').open() as fd:
    cues=list(csv.DictReader(fd,delimiter='\t'))
assert len(cues)==56 and all(0<=float(i['start'])<float(i['end'])<=300 for i in cues)
assert all(float(a['end'])<=float(z['start']) for a,z in zip(cues,cues[1:]))
for p in (b/'logs').glob('*-image.json'):
    name=p.stem[:-6];entry=json.loads(p.read_text())
    check(b/'outputs/frames'/(name+'.png'),entry['sha256'])
    check(b/'prompts'/(name+'-image.txt'),entry['prompt_sha256'])
for job in conform['jobs']:
    name=job['take']
    entry=load('logs/'+name+'.json')
    check(b/'outputs/takes'/(name+'.mp4'),entry['sha256'])
    check(b/'prompts'/(name+'.txt'),entry['prompt_sha256'])
    for arg in entry['conditions']:
        check(root/arg['path'],arg['sha256'])
slow=b/'outputs/impact-1x-05x.mp4'
c=cv2.VideoCapture(str(slow),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
samples=[]
while True:
    ok,img=c.read()
    if not ok:break
    samples.append(cv2.resize(cv2.cvtColor(img,cv2.COLOR_BGR2GRAY),(176,84),interpolation=cv2.INTER_AREA))
c.release()
a=np.array(samples,dtype=np.float32)
assert len(a)==621
delta=np.abs(a[:207].repeat(2,axis=0)-a[207:]).mean(axis=(1,2))
assert delta.max()<1
out=dict(master=finish['master'],screen=finish['screen'],subtitles=len(cues),
         verified_image_jobs=conform['images'],verified_video_jobs=len(conform['jobs']),
         slow=dict(sha256=sha(slow),frames=len(a),native=207,half=414,
         measurement='Each slow frame compared with corresponding native frame after 176x84 grayscale reduction. Range 0 to 255.',
         max_mean_absolute_error=float(delta.max()),mean_absolute_error=float(delta.mean())))
(b/'logs/release.json').write_text(json.dumps(out,indent=2)+'\n')
print('Release verified:',out['screen']['sha256'],out['verified_video_jobs'],out['slow']['max_mean_absolute_error'])

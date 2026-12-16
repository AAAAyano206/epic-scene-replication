"""Decode every release print and trace the stunt back to the final picture lock."""
import hashlib,json,subprocess as sp
from pathlib import Path
import re
from fractions import Fraction

d=Path(__file__).resolve().parents[1]
tmp=d.parents[1]/'.runtime/velocity11'
def sha(f):
    with f.open('rb') as fd:
        return hashlib.file_digest(fd,'sha256').hexdigest()
def dump(f):
    b=sp.check_output(['ffmpeg','-v','error','-nostdin','-i',f,'-map','0:v:0','-c','copy','-f','framehash','-hash','sha256','-'],text=True)
    items=[row.split(',') for row in b.splitlines() if not row.startswith('#')]
    return [x[-1].strip() for x in sorted(items,key=lambda row:int(row[2]))]
def verify(name,count,need_audio):
    f=d/(name+'.mp4')
    meta=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',f]))
    v=meta['streams'][0]
    assert Fraction(v['r_frame_rate'])==24 and int(v['nb_frames'])==count and abs(float(v['duration'])-count/24)<.001
    audio=[r for r in meta['streams'] if r['codec_type']=='audio']
    assert bool(audio)==need_audio
    for a in audio:
        assert int(a['sample_rate'])==48000 and abs(float(a['duration'])-count/24)<.001 and int(a['channels'])==2
    progress=sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-threads','2','-i',f,'-map','0:v:0','-map','0:a?','-progress','pipe:1','-nostats','-fps_mode','passthrough','-f','null','-'],text=True)
    actual=int(re.findall(r'^frame=(\d+)',progress,re.M)[-1])
    assert actual==count and 'progress=end' in progress,(name,actual)
    print(name,actual,flush=True)
    return dict(file=str(f.relative_to(d)),sha256=sha(f),bytes=f.stat().st_size,width=v['width'],height=v['height'],fps=24,decoded=actual,seconds=float(v['duration']),stereo=need_audio)
master=d/'outputs/velocity.mp4'
picture=dump(master)
assert len(picture)==7200
evidence={'packets':len(picture),'collision':[4602,5032],'collision_packets_sha256':hashlib.sha256(''.join(picture[4602:5032]).encode()).hexdigest()}
if (tmp/'locked.mp4').exists():
    assert dump(tmp/'locked.mp4')==picture
    evidence['identical_to_picture_lock']=True
if (tmp/'rollover.mp4').exists():
    sequence=dump(tmp/'rollover.mp4')
    assert sequence==picture[4602:5032], [k for k,(a,b) in enumerate(zip(sequence,picture[4602:5032]))if a!=b][:10]
    evidence.update(quarter_speed_input_sha256=sha(tmp/'rollover.mp4'),matched_collision_packets=len(sequence))
    assert evidence['quarter_speed_input_sha256'] in (d/'slow/README.md').read_text()
if (tmp/'review.mp4').exists():
    review=dump(tmp/'review.mp4')
    changed=[i for i,(u,v) in enumerate(zip(review,picture)) if u!=v]
    assert len(review)==len(picture) and changed==list(range(5981,6041))
    evidence.update(before_reverse_sha256=sha(tmp/'review.mp4'),changed_only=[5981,6041],unchanged_frames=7140)
def soundhash(f):
    return sp.check_output(['ffmpeg','-nostdin','-v','error','-i',f,'-map','0:a:0','-c','copy','-f','hash','-hash','sha256','-'],text=True).strip()
hashes={soundhash(f) for f in [master,d/'sound/program.m4a',d/'outputs/velocity-screen.mp4',d/'outputs/velocity-watch.mp4']}
assert len(hashes)==1, hashes
evidence['identical_audio_payload']=hashes.pop()
print(evidence,flush=True)
prints=[('outputs/velocity',7200,True),('outputs/velocity-screen',7200,True),('outputs/velocity-watch',7200,True),
        ('outputs/reel',1440,True),('outputs/compare',1440,False),('outputs/action',430,True),('slow/collision-quarter',1720,False)]
evidence['prints']=[verify(*spec) for spec in prints]
assert evidence['prints'][-1]['sha256']==json.loads((d/'slow/collision-quarter.check.json').read_text())['output_sha256']
(d/'evidence/release.json').write_text(json.dumps(evidence,indent=2)+'\n')

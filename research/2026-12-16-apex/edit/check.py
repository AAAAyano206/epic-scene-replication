"""Decode every release print and trace the stunt back to the final picture lock."""
import hashlib,json,subprocess as sp
from pathlib import Path
import re
from fractions import Fraction

d=Path(__file__).resolve().parents[1]
tmp=d.parents[1]/'.runtime/apex12'
def sha(f):
    with f.open('rb') as fd:
        return hashlib.file_digest(fd,'sha256').hexdigest()
def dump(f):
    b=sp.check_output(['ffmpeg','-v','error','-nostdin','-i',f,'-map','0:v:0','-c','copy','-f','framehash','-hash','sha256','-'],text=True)
    items=[row.split(',') for row in b.splitlines() if not row.startswith('#')]
    return [x[-1].strip() for x in sorted(items,key=lambda row:int(row[2]))]
def verify(name,count,need_audio,rate=24):
    f=d/(name+'.mp4')
    meta=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',f]))
    v=meta['streams'][0]
    assert Fraction(v['r_frame_rate'])==rate and int(v['nb_frames'])==count and abs(float(v['duration'])-count/rate)<.001
    audio=[r for r in meta['streams'] if r['codec_type']=='audio']
    assert bool(audio)==need_audio
    for a in audio:
        assert int(a['sample_rate'])==48000 and abs(float(a['duration'])-count/rate)<.001 and int(a['channels'])==2
    progress=sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-threads','2','-i',f,'-map','0:v:0','-map','0:a?','-progress','pipe:1','-nostats','-fps_mode','passthrough','-f','null','-'],text=True)
    actual=int(re.findall(r'^frame=(\d+)',progress,re.M)[-1])
    assert actual==count and 'progress=end' in progress,(name,actual)
    print(name,actual,flush=True)
    return dict(file=str(f.relative_to(d)),sha256=sha(f),bytes=f.stat().st_size,width=v['width'],height=v['height'],fps=rate,decoded=actual,seconds=float(v['duration']),stereo=need_audio)
master=d/'outputs/apex.mp4'
picture=dump(master)
assert len(picture)==7200
evidence={'packets':len(picture),'collision':[4602,5032],'collision_packets_sha256':hashlib.sha256(''.join(picture[4602:5032]).encode()).hexdigest()}
before=dump(d.parent/'2026-12-16-velocity/outputs/velocity.mp4')
assert len(before)==len(picture)
plan=json.loads((d/'evidence/assembly.json').read_text())
ranges=[(x['at'],x['at']+x['frames']) for x in plan if x['changed']]
diff=[i for i,(u,v)in enumerate(zip(before,picture)) if u!=v]
assert diff and all(any(a<=i<b for a,b in ranges)for i in diff)
assert all(any(a<=i<b for i in diff) for a,b in ranges)
evidence.update(changed_ranges=ranges,changed_picture_packets=len(diff),same_picture_packets=7200-len(diff))
if (tmp/'action.mp4').exists():
    assert dump(tmp/'action.mp4')==picture[4602:5032]
    evidence['action_master_packets_match']=430
def checkprint():
    for n in ('apex','apex-screen','apex-watch'):
        yield verify('outputs/'+n,7200,True)
    for n,duration,audio in [('load',192,True),('action',430,True),('reel',830,True),('compare',830,False),('quarter',632,True),('pair',632,True),('whole-slow',1720,False)]:
        yield verify('outputs/'+n,duration,audio)
    yield verify('screen/highspeed',632,False,96)
    yield verify('screen/expose',158,False)
    yield verify('cinema/witness',632,False)
    yield verify('roll/roll',226,False)
evidence['prints']=list(checkprint())
for file in (d/'screen/highspeed.mp4',d/'cinema/witness.mp4'):
    frames=sp.check_output(['ffmpeg','-threads','2','-v','error','-i',file,'-an','-threads','1','-f','framemd5','-'],text=True)
    ids=[r.rsplit(',',1)[1].strip() for r in frames.splitlines() if not r.startswith('#')]
    assert len(ids)==632 and len(set(ids))==632
    evidence[file.stem+'_distinct_decoded']=len(set(ids))
(d/'evidence/verify.json').write_text(json.dumps(evidence,indent=2)+'\n')

"""Verify an exported, already-recovered RGB job and deliver two time bases."""
import subprocess as sp,sys,hashlib,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'g33-parent/programs'))
from review import review,sha,D
def collect(folder,name,buffer):
    q=D/folder;e=q/'evidence';raw=q/'takes'/(name+'.mp4');full=q/'outputs'/(name+'.mp4');slow=q/'outputs'/(name+'-slow.mp4')
    lines=(e/(name+'-recovery.txt')).read_text().splitlines()
    assert lines[0].split()[0]==sha(raw)
    settings=json.loads((e/(name+'-settings.json')).read_text())
    i=int(name.split('-')[-1])
    assert settings['steps']==14 and settings['seed']==(9652971+i if i<3 else 9653171+i-3)
    records=[json.loads(r)for r in (e/(name+'.ndjson')).read_text().splitlines()]
    for key in ('guide','pressure','parent' if name.startswith('parent') else 'isolate'):
        assert [p['step'] for p in records if p['event']==key]==list(range(14))
    assert next(p['map_sha256']for p in records if p['event']=='encoded')==sha(D/'evidence/pulse.npz')
    kind=name.split('-')[0]
    reference=D/{'parent':'joint/joint.mp4','split':'g38-inverse/outputs/inverse.mp4'}.get(kind,'g44-surface/outputs/surface.mp4')
    assert records[0]['sha256']==sha(reference)
    if not name.startswith('parent'):
        parent=[json.loads(l)for l in (D/'g43-motion/evidence'/f'parent-{i}.ndjson').read_text().splitlines()]
        assert [p['digest']for p in records if p['event']=='isolate']==[p['digest']for p in parent if p['event']=='parent']
        assert all(p['off_error']==0 for p in records if p['event']=='isolate')
    for src,dest,fl in [(raw,full,['-vf','crop=1344:624:0:72','-frames:v','96']),(full,slow,['-vf','setpts=N/(6*TB)','-r','6'])]:
        sp.run(['ffmpeg','-xerror','-loglevel','error','-nostdin','-y','-threads','2','-i',str(src),*fl,'-an','-threads','3','-c:v','libx264','-preset','veryfast','-crf','14','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],check=True)
    for p,n,f in [(raw,107,24),(full,96,24),(slow,96,6)]:
        stats=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(p)]))['streams'][0]
        assert int(stats['nb_frames'])==n and stats['r_frame_rate']==str(f)+'/1'
    review(folder,name,buffer)
if __name__=='__main__':collect(sys.argv[1],sys.argv[2],Path(sys.argv[3]))

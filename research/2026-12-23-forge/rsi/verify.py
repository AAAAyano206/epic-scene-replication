"""Cross-check raw video provenance and every sampler trace without model weights."""
import hashlib,json,sys,subprocess
from pathlib import Path
D=Path(__file__).resolve().parents[1];E=D/'evidence';B=D.parent/'2026-12-23-rebar'
def hashfile(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def video(p,n,rate):
    s=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_streams','-of','json',str(p)]))['streams'][0]
    assert int(s['nb_frames'])==n and s['r_frame_rate']==str(rate)+'/1',(p,s['nb_frames'],s['r_frame_rate'])
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-threads','2','-i',str(p),'-f','null','-'],check=True)
def verify(groups):
    ids=set()
    for group in groups:
        condition={'joint':'pulse','fused':'reject'}.get(group,group)
        field=(E if condition!='reject' else D/'feedback')/(condition+'.npz')
        source={'joint':D/'joint/joint.mp4','fused':D/'neural2/outputs/A.mp4'}.get(group,B/'outputs/support.mp4')
        for i in range(3):
            name=group+'-'+str(i)
            info=json.loads((E/(name+'-settings.json')).read_text())
            assert info['seed']==9652271+i and info['anchor']==.62 and info['steps']==14
            assert info['name']==name and info['clip']==group+'.mp4' and info['map']==group+'.npz'
            log=[json.loads(l) for l in (E/(name+'.ndjson')).read_text().splitlines()]
            assert log[0]['sha256']==hashfile(source)
            assert next(x for x in log if x['event']=='encoded')['map_sha256']==hashfile(field)
            for event in ['guide']+(['pressure'] if condition in ('pulse','reject') else [])+(['reject'] if condition=='reject' else []):
                assert [x['step']for x in log if x['event']==event]==list(range(14))
            raw=D/'takes'/(name+'.mp4')
            lines=(E/(name+'-recovery.txt')).read_text().splitlines()
            assert lines[0].split()[0]==hashfile(raw) and lines[1] not in ids
            ids.add(lines[1])
            video(raw,107,24)
            video(D/'outputs'/(name+'.mp4'),96,24)
            video(D/'outputs'/(name+'-slow.mp4'),96,6)
            print(name,lines[-1].split()[1],int(lines[3])-int(lines[2]),'seconds',flush=True)
if __name__=='__main__':verify(sys.argv[1:] or ['base','learned','pulse','joint'])

"""Check the two full screenings, the original packet stream and the actual deliverables."""
import hashlib
import json
from pathlib import Path
import subprocess as sp
from examine import base,original,repo,v2,read
from assemble import probe,audio_packet_hash,sha256
from check import approved
import cv2,numpy as np

def packets(path):
    lines=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_packets','-show_entries',
        'packet=pts_time,data_hash','-show_data_hash','sha256','-of','json',path])
    # Input B frames are not in display order. Address frames by presentation time.
    vals={}
    for packet in json.loads(lines)['packets']:
        f=float(packet['pts_time'])*24
        assert abs(round(f)-f)<.01 and round(f) not in vals,(path,f)
        vals[round(f)]=packet['data_hash']
    assert set(vals)==set(range(7200)),path
    return vals
def verify():
    rows=approved()
    out=base/'outputs'
    prev=v2/'outputs/tideline-ii.mp4'
    master=out/'tideline-iii.mp4'
    stream=out/'tideline-iii-screen.mp4'
    before=packets(prev)
    after=packets(master)
    changed=[]
    passed=0
    for i,(old,c) in enumerate(zip(original,rows),1):
        frames=range(c['at'],c['at']+c['frames'])
        same=sum(before[j]==after[j] for j in frames)
        if old==c:
            assert same==c['frames'],(i,same)
            passed+=same
        else:
            assert same==0,(i,same)
            changed.append(i)
    audio=audio_packet_hash(prev)
    assert audio_packet_hash(master)==audio_packet_hash(stream)==audio
    assert sha256(out/'tideline-iii.srt')==sha256(v2/'outputs/tideline-ii.srt')
    summary=dict(changed=changed,unchanged_packets=passed,new_frames=sum(c['frames'] for c in rows if c['kind']=='pickup'),
                 audio_packet_sha256=audio,master_sha256=sha256(master),verified=[])
    for f,n,has_audio in [(master,7200,True),(stream,7200,True),(out/'preview.mp4',1008,True),
                            (out/'compare.mp4',sum(rows[j-1]['frames'] for j in [54,56,84,86,35,75]),False)]:
        metadata=probe(f)
        assert metadata['frames']==n and metadata['fps']=='24/1' and abs(metadata['seconds']-n/24)<.025,(f,metadata)
        if has_audio:assert abs(metadata['audio_seconds']-n/24)<.045,(f,metadata)
        else:assert metadata['audio_seconds'] is None
        fp=sp.run(['ffmpeg','-loglevel','error','-nostdin','-xerror','-threads','2','-i',f,'-map','0','-progress','pipe:1','-f','null','-'],
                  capture_output=True,check=True,text=True)
        decoded=int([v for v in fp.stdout.splitlines() if v.startswith('frame=')][-1].split('=')[1])
        assert decoded==n
        summary['verified'].append(dict(name=f.name,decoded=decoded,**metadata))
        print(f.name,decoded,flush=True)
    (base/'logs/verify.json').write_text(json.dumps(summary,indent=2)+'\n')
    sample=[c['at']+c['frames']//2 for i,c in enumerate(rows,1) if i in changed]
    ims=[]
    for n,im in zip(changed,read(stream,sample)):
        m=cv2.resize(im,(368,172),interpolation=cv2.INTER_AREA)
        cv2.putText(m,str(n),(10,20),0,.55,(120,216,255),1,cv2.LINE_AA)
        ims.append(m)
    while len(ims)%3:ims.append(np.zeros_like(ims[0]))
    cv2.imwrite(str(base/'shots/finished.jpg'),np.vstack([np.hstack(ims[i:i+3]) for i in range(0,len(ims),3)]))
    print('matching unchanged frames',passed,'new content',summary['new_frames'])
if __name__=='__main__':verify()

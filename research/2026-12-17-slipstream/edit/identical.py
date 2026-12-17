"""Verify all delivered raw 4:2:0 planes in presentation order independently of timestamps."""
from pathlib import Path
import hashlib,subprocess as sp,json
root=Path(__file__).resolve().parents[1]
def frames(p):
    payload=sp.check_output(['ffmpeg','-v','error','-nostdin','-xerror','-threads','2','-i',root/p,
        '-map','0:v','-an','-fps_mode','passthrough','-pix_fmt','yuv420p','-threads','1','-f','framehash','-hash','sha256','-'])
    rows=[s.split(b',') for s in payload.splitlines() if not s.startswith(b'#')]
    assert len(rows)==2150
    assert [int(s[2])for s in rows]==list(range(2150))
    assert all(int(s[4])==2592000 for s in rows)
    return [s[-1].strip() for s in rows]
a=frames('screen/native.mp4')
b=frames('outputs/slow.mp4')
assert a==b and len(set(a))==2150
r=dict(source_fps=120,slow_fps=24,format='1920x900 yuv420p',frames=len(a),identical_decoded_frames=sum(x==y for x,y in zip(a,b)),
       different_frames=len(set(a)),ordered_frame_sha256=hashlib.sha256(b''.join(a)).hexdigest())
(root/'evidence/identical.json').write_text(json.dumps(r,indent=2)+'\n')
print(r)

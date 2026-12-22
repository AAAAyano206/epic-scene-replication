"""Hash public inputs and releases, check stream timing and count decoded duplicates."""
import subprocess as sp
import json,hashlib
from pathlib import Path
import cv2 as cv,numpy as np
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
b=d.parent/'2026-12-22-bearing'
c=d.parent/'2026-12-21-fourway'
results={}
def inspect(path):
    with path.open('rb') as fp:res={'sha256':hashlib.file_digest(fp,'sha256').hexdigest(),'bytes':path.stat().st_size}
    if path.suffix=='.mp4':
        stream=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,nb_frames,avg_frame_rate,r_frame_rate,duration,codec_name','-of','json',str(path)]))['streams'][0]
        res.update(stream)
        cap=cv.VideoCapture(str(path))
        last=None;errors=[];n=0
        while True:
            ok,img=cap.read()
            if not ok:break
            if last is not None and np.array_equal(last,img):errors.append(n)
            last=img;n+=1
        cap.release()
        assert n==int(stream['nb_frames'])
        res['equal_to_previous']=errors
        if path.parent==d/'outputs':
            assert abs(float(stream['duration'])-(16 if path.stem=='slow' else 4))<.001,(path,stream)
            assert not errors,(path,errors)
    return res
for f in [b/'outputs/seat.mp4',b/'outputs/seated.mp4',b/'outputs/final.mp4',b/'inputs/seated.mp4',b/'inputs/seated.npz',b/'seat/base-120.mp4',b/'seat/ids.npz',c/'outputs/c3.mp4',c/'prompts/hero.png',c/'prompts/end.png']+[x for k in ['inputs','outputs','prompts','takes'] for x in sorted((d/k).glob('*')) if not x.name.startswith('.')]:
    results[str(f.relative_to(d.parent))]=inspect(f)
(d/'evidence/files.json').write_text(json.dumps(results,indent=2)+'\n')
print('checked',len(results))

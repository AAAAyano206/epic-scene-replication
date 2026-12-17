"""Inventory original images, video and public timing records. No server logs are published."""
import json, csv, subprocess as sp, hashlib
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parents[1]
ev=root/'evidence'
jobs=json.loads((ev/'jobs.json').read_text())
total=0
used=set(m['clip'] for m in json.loads((ev/'cut.json').read_text())) if (ev/'cut.json').exists() else set()
used_stills={(root/'prompts'/(n+'.args')).read_text().strip().split()[3] for n in used}
def hashfile(p):
    with p.open('rb') as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()
with (ev/'manifest.csv').open('w') as table:
    w=csv.writer(table,lineterminator='\n')
    w.writerow(['name','mode','input','seed','requested_s','sha256','bytes','width','height','fps','frames','duration_s','wall_s','job','in_edit'])
    for fn in sorted([*(root/'stills').glob('*.png'),*(root/'takes').glob('*.mp4')]):
        name=fn.stem
        image=fn.suffix=='.png'
        pic,seed,s,first=(root/'prompts'/(name+'.args')).read_text().strip().split()
        key=name+('-image' if image else '-video')
        job=jobs[key]
        assert (root/'prompts'/(key+'.txt' if image else name+'.txt')).is_file()
        if image:
            with Image.open(fn) as im:
                width,height=im.size
                im.verify()
            n=fps=dur='';label='text';i=pic
        else:
            label='stills/'+first+'.png'
            assert (root/label).exists()
            stream=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_streams','-of','json',str(fn)]))['streams'][0]
            width,height,n,fps,dur=[stream[k] for k in ('width','height','nb_frames','avg_frame_rate','duration')]
            total+=float(dur);i=seed
        w.writerow([name,'image' if image else 'fl2va',label,i,'' if image else s, hashfile(fn),fn.stat().st_size,width,height,fps,n,dur,job['wall_s'],job.get('job',key),int(name in (used_stills if image else used))])
print('jobs',len(jobs),'video duration',total,'unique takes selected',len(used))

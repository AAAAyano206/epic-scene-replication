"""Replace only selected negatives on the locked five-minute timeline."""
from pathlib import Path
import sys,json,os,hashlib,subprocess as sp
home=Path(__file__).resolve().parents[1]
root=home.parents[1]
scratch=root/'.runtime/apex12'
prev=home.parent/'2026-12-16-velocity'
sys.path.insert(0,str(prev/'edit'))
import photograph as camera
from PIL import Image
import cv2 as cv
import numpy as np
cv.setNumThreads(2)
read=camera.read
save=camera.save
shots=read(prev/'edit/plan.json')
original=read(prev/'evidence/assembly.json')
out=home/'outputs'
cache=scratch/'shots'
cache.mkdir(parents=True,exist_ok=True)
overrides=set()
def change(k,source,beat,**opts):
    a=shots[k-1]
    overrides.add(k)
    a.update(source=str((home/source).resolve().relative_to(root)),beat=beat,take=Path(source).stem,first=0,count=a['frames'],original=False)
    a.update(opts)
def picks():
    change(103,'screen/expose.mp4','白条右前角在黄车左后轮拱连续两次接触，黄车贴近白实线后回正，两车脱开',style='follow',power=1.0)
    change(105,'roll/roll.mp4','白条车爬墩、侧落、倒扣滑停，移除没有附着过程的黑块')
    opts=read(home/'edit/selection.json')
    for h in opts:
        change(**h)
def develop(row):
    # Shutter captured before this step, from the three sub-exposures in temporal.py.
    src=root/row['source']
    assert row['frames']==158 and row['at']==4602
    key=hashlib.sha256(src.read_bytes()+Path(__file__).read_bytes()).hexdigest()[:24]
    path=cache/('lab-'+key+'.mp4')
    if path.exists():return path
    f=camera.f
    enc=[*f.FFMPEG,'-y','-f','rawvideo','-s','1920x900','-r','24','-pix_fmt','rgb24','-i','-','-an','-c:v','libx264','-threads','2','-preset','veryfast','-crf','14','-pix_fmt','yuv420p',*f.COLOR_TAGS,'-map_metadata','-1',path]
    with sp.Popen(enc,stdin=sp.PIPE) as target:
        for n,im in enumerate(camera.decode(row)):
            idx=row['at']+n
            rgb=cv.cvtColor(camera.camera(im,row,n),cv.COLOR_BGR2RGB)
            line=next((v for v in camera.dialogue if v.first_frame<=idx<v.end_frame),None)
            if line:
                x,y,l=camera.masks[line.text]
                f.alpha_over(rgb,l,x,y)
            target.stdin.write(rgb.data)
        target.stdin.close()
        assert target.wait()==0 and n==157
    return path
def run(fragment=False):
    picks()
    save(home/'edit/plan.json',shots)
    oldlist=camera.tmp/'locked.list'
    files=[Path(s[6:-1]) for s in oldlist.read_text().splitlines()[1:]] if oldlist.exists() else []
    assert not files or len(files)==len(shots)
    parts=[]
    stats=[]
    for k,row in enumerate(shots,1):
        if fragment and k not in (103,104,105): continue
        if k in overrides:
            camera.cache=cache
            p=develop(row) if k==103 else camera.paint(k,row)
        elif files and files[k-1].exists():p=files[k-1]
        else:
            camera.cache=camera.tmp/'shots'
            p=camera.paint(k,row)
        expected=original[k-1]
        sha=camera.f.sha256(p)
        if k not in overrides: assert sha==expected['content'],(k,sha)
        parts.append(p)
        stats.append(dict(i=k,at=row['at'],frames=row['frames'],v11=expected['content'],v12=sha,changed=sha!=expected['content']))
    camera.tmp=scratch
    if fragment:
        camera.mux(parts,scratch/'action.mp4')
        return
    assert sum(x['frames']for x in stats)==7200
    save(home/'evidence/assembly.json',stats)
    camera.mux(parts,out/'apex.mp4',home/'sound/program.m4a')
    print(sum(x['frames']for x in stats if x['changed']), 'frames reconformed')
if __name__=='__main__':run('--fragment' in sys.argv)

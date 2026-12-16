"""Conform one unbroken negative to the existing picture and the new dialogue mix."""
from pathlib import Path
import sys,subprocess as sp,json,hashlib
from importlib.util import spec_from_file_location,module_from_spec
import numpy as np
import cv2 as cv
cv.setNumThreads(1)
home=Path(__file__).resolve().parents[1]
root=home.parents[1]
prev=home.parent/'2026-12-16-runout'
scratch=root/'.runtime/breakwater14'
sys.path.insert(0,str(home.parent/'2026-12-16-velocity/edit'))
import photograph as camera
read=camera.read;save=camera.save
shots=read(prev/'edit/plan.json')
old=read(prev/'evidence/assembly.json')
out=home/'outputs';out.mkdir(exist_ok=True)
source=home/'screen/exposure.mp4'
beats=[
    '黑车从左后方追近，右前包角擦到黄车左后轮拱。黄车右避后纠偏，两车脱开，蓝车留在远处主路',
    '摄影机升高后向左绕，黄车沿右侧岔路驶出，黑车继续向左偏，露出坡鼻',
    '黑车左前轮上坡，车身向右倾，先侧落再以车顶接地，滑过桥缝后倒扣停下']
def lock():
    for k in range(102,105):
        row=shots[k]
        row.update(source=str(source.relative_to(root)),take='exposure',beat=beats[k-102],
            first=row['at']-4602,count=row['frames'],width=1920,height=900,left=0,top=0,flip=False,
            original=False,grade=0,style='crane',power=0.,events=[])
        row.pop('extra',None)
    assert [r['first'] for r in shots[102:105]]==[0,158,204]
    save(home/'edit/plan.json',shots)
def develop():
    f=camera.f
    # Plate already contains lens response and the weighted shutter. Burn exactly the locked captions.
    key=hashlib.sha256(source.read_bytes()+Path(__file__).read_bytes()).hexdigest()[:20]
    path=scratch/('crane-'+key+'.mp4')
    if path.exists():return path
    enc=[*f.FFMPEG,'-y','-f','rawvideo','-s','1920x900','-r','24','-pix_fmt','rgb24','-i','-','-an','-c:v','libx264','-threads','2','-preset','veryfast','-crf','14','-pix_fmt','yuv420p',*f.COLOR_TAGS,'-map_metadata','-1',path]
    decode=[*f.FFMPEG,'-threads','2','-i',source,'-an','-pix_fmt','rgb24','-f','rawvideo','-']
    with sp.Popen(decode,stdout=sp.PIPE) as proc,sp.Popen(enc,stdin=sp.PIPE) as target:
        for n in range(430):
            rgb=np.frombuffer(f.read_exact(proc.stdout,f.FRAME_BYTES),np.uint8).reshape(900,1920,3).copy()
            line=next((v for v in camera.dialogue if v.first_frame<=4602+n<v.end_frame),None)
            if line:
                x,y,l=camera.masks[line.text]
                f.alpha_over(rgb,l,x,y)
            target.stdin.write(rgb.data)
        target.stdin.close()
        assert proc.stdout.read()==b'' and proc.wait()==target.wait()==0
    return path
def run():
    lock()
    # Public repro needs the previous master, never a private cache of individual shots.
    base=prev/'outputs/runout.mp4'
    proof=next(x for x in read(home/'evidence/negative.json') if x['source'].endswith('runout.mp4'))
    assert camera.f.sha256(base)==proof['sha256']
    scratch.mkdir(exist_ok=True,parents=True)
    lead=scratch/'lead.mp4';tail=scratch/'tail.mp4'
    ff=['ffmpeg','-nostdin','-v','error','-y']
    sp.run([*ff,'-i',base,'-map','0:v:0','-frames:v','4602','-c','copy',lead],check=True)
    clock='setts=pts=(N-2)*512+round((PTS-DTS)/512)*512:dts=(N-2)*512:duration=512:time_base=1/12288'
    sp.run([*ff,'-ss','209.666667','-i',base,'-map','0:v:0','-c','copy','-bsf:v',clock,tail],check=True)
    new=develop()
    parts=[lead,new,tail];stats=[]
    negative_hash=camera.f.sha256(new)
    for k,row in enumerate(shots):
        diff=102<=k<105
        h=negative_hash if diff else old[k]['v13']
        stats.append(dict(i=k+1,at=row['at'],frames=row['frames'],v13=old[k]['v13'],v14=h,changed=diff,offset=row['first'] if diff else 0))
    assert sum(x['frames'] for x in stats)==7200
    save(home/'evidence/assembly.json',stats)
    concat=scratch/'breakwater.list'
    concat.write_text('ffconcat version 1.0\n'+''.join("file '"+str(p.resolve())+"'\n"for p in parts))
    dest=out/'breakwater.mp4'
    sp.run([*ff,'-f','concat','-safe','0','-i',concat,'-i',home/'sound/program.m4a','-map','0:v','-map','1:a',
        '-c','copy','-bsf:v',clock,'-movflags','+faststart','-metadata','title=第二轨    SECOND TRACK',dest],check=True)
    pts=sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','packet=pts','-of','csv=p=0',dest],text=True)
    assert sorted(map(int,pts.splitlines()))==[512*i for i in range(7200)]
    print('7200 frames. One continuous 430-frame insert between 138 retained edits.')
if __name__=='__main__':
    if '--plan' in sys.argv:lock()
    else:run()

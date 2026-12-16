"""Compose each action shot from the clean source, then put back the original overlays once."""
from pathlib import Path
import os,sys
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='2')
import argparse,hashlib,json,subprocess as sp,math,time,importlib.util
import cv2 as cv
import numpy as np
from PIL import Image
me=Path(__file__).resolve()
b=me.parents[1];root=b.parents[1];old=b.parent/'2026-12-16-contact'
tmp=root/'.runtime/velocity11';tmp.mkdir(parents=True,exist_ok=True)
cache=tmp/'shots';cache.mkdir(exist_ok=True)
sys.path[:0]=[str(b.parent/'2026-12-15-recast'),str(b/'optics')]
# import the exact 10.2 subtitle rasterizer, FFmpeg colour transform and static cut data
if __name__=='__main__':
    sys.path.remove(str(me.parent))
import assemble as legacy
from shutter import apply
f=legacy.f
cv.setNumThreads(2)
def read(p):return json.loads(p.read_text())
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=1)+'\n')
base=read(old/'assembly/guard-edit.json')
logs=read(old/'logs/guard.json')['shots']
dialogue=f.load_dialogue(old/'sync/captions.tsv')
masks={v.text:f.subtitle_layer(v.text) for v in dialogue}
graphics=f.gfx_inventory(root/'.runtime/recast/gfx')
def shake(row,t):
    """Short sprung camera movements in sensor pixels, gated by passing and impact events."""
    style=row['style']; power=row['power'];n=row['frames']
    q={'pass':.82,'wheel':1.1,'wide':.05,'follow':.75,'impact':.45}.get(style,.0)*power
    s=(t+row['at'])/24.
    x=q*(1.9*math.sin(17.1*s)+.75*math.sin(33.2*s+1.5)+.54*math.sin(51.3*s+1.8))
    y=q*(1.45*math.sin(21.1*s+.2)+.95*math.sin(40.5*s-.3)+.5*math.sin(63.45*s+.4))
    roll=q*(.045*math.sin(s*14.3)+.022*math.sin(s*22.7))
    for hit,side,down,twist,tau in row.get('events',[]):
        age=t-hit
        if not 0<=age<=tau*5:continue
        g=math.exp(-age/tau)
        x+=side*g*math.cos(age*.925);y+=down*g*math.cos(age*1.26)
        roll+=twist*g*math.cos(age*.75)
    return x,y,roll
def camera(a,row,t):
    x,y,angle=shake(row,t)
    z=1.008 if row['style'] not in ('impact','wide') else (1.003 if row['style']=='wide' else 1.012)
    for hit,side,down,twist,tau in row.get('events',[]):
        z=max(z,1+(abs(down)+abs(twist)*17+4)/449,(abs(side)+abs(twist)*8+965)/960)
    m=cv.getRotationMatrix2D((959.5,449.5),angle,z)
    m[:,2]+=(x,y)
    frame=cv.warpAffine(a,m,(1920,900),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    return frame
def decode(row):
    source=root/row['source'];h=row.get('height',row['width']*15//32)
    cmd=[*f.FFMPEG,'-ss',f"{row['first']/24:.9f}",'-i',source,'-an','-frames:v',str(row['count'])]
    vf=[f"crop={row['width']}:{h}:{row['left']}:{row['top']}"]
    if row['flip']:vf+=['hflip']
    vf+=[legacy.grade(row['grade']),*row.get('extra',[]),'scale=1920:900:flags=lanczos+accurate_rnd:out_color_matrix=bt709','setsar=1','unsharp=5:5:0.16:3:3:0','noise=c0s=2:c0f=t+u:c0_seed=619','format=bgr24']
    cmd+=['-vf',','.join(vf),'-f','rawvideo','-pix_fmt','bgr24','-']
    with sp.Popen(cmd,stdout=sp.PIPE)as proc:
        last=-1
        for k in f.nearest_indices(row['count'],row['frames']):
            while last<k:
                a=f.read_exact(proc.stdout,f.FRAME_BYTES)
                assert len(a)==f.FRAME_BYTES,(row['source'],row['first'],last,k)
                last+=1
            yield np.frombuffer(a,np.uint8).reshape(900,1920,3)
        while proc.stdout.read(262144):pass
        assert proc.wait()==0
def paint(i,row):
    source=root/row['source']
    if row.get('original'):
        seed=logs[row['orig']-1]
        path=tmp.parent/'contact10/cache/shots'/seed['file']
        if path.is_file():return path
        return f.render_shot(row['orig'],base[row['orig']-1],f.source_probe(source),dialogue,masks,graphics,cache)[0]
    stamp=hashlib.sha256()
    for path in [source,me,b/'optics/shutter.py',old/'sync/captions.tsv']:
        with path.open('rb')as h:stamp.update(hashlib.file_digest(h,'sha256').digest())
    stamp.update(json.dumps(row,sort_keys=True,ensure_ascii=False).encode())
    name=f"{row['at']:04d}-"+stamp.hexdigest()[:20]
    target=cache/(name+'.mp4');partial=cache/(name+'.tmp.mp4')
    if target.exists():return target
    started=time.monotonic()
    dec=iter(decode(row));cur=next(dec);prior=cur
    cmd=[*f.FFMPEG,'-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x900','-r','24','-i','-','-an','-c:v','libx264','-threads','2','-preset','veryfast','-crf','14','-pix_fmt','yuv420p',*f.COLOR_TAGS,'-map_metadata','-1',partial]
    with sp.Popen(cmd,stdin=sp.PIPE)as enc:
        for k in range(row['frames']):
            nxt=next(dec,cur)
            idx=row['at']+k
            power=row['power']
            if k==0 or k==row['frames']-1:power*=.52
            if row['style']!='lock':
                picture=camera(apply(prior,cur,nxt,row['style'],power),row,k)
            else:picture=cur
            rgb=cv.cvtColor(picture,cv.COLOR_BGR2RGB)
            if idx in graphics:
                with Image.open(graphics[idx])as im:f.alpha_over(rgb,np.asarray(im.convert('RGBA')))
            line=next((v for v in dialogue if v.first_frame<=idx<v.end_frame),None)
            if line:
                x,y,l=masks[line.text];f.alpha_over(rgb,l,x,y)
            enc.stdin.write(rgb.data)
            prior=cur;cur=nxt
        enc.stdin.close()
        assert enc.wait()==0
    assert f.video_probe(partial)['frames']==row['frames']
    partial.replace(target)
    print('rendered',i,row['orig'],row['at'],row['frames'],row['take'],round(time.monotonic()-started,2),flush=True)
    return target
def mux(parts,out,mix=None):
    lst=tmp/(out.stem+'.list')
    lst.write_text('ffconcat version 1.0\n'+''.join("file '"+str(p.resolve())+"'\n" for p in parts))
    cmd=[*f.FFMPEG,'-y','-f','concat','-safe','0','-i',lst]
    if mix:cmd+=['-i',mix,'-map','0:v','-map','1:a']
    cmd+=['-c','copy','-movflags','+faststart','-metadata','title=第二轨    SECOND TRACK',out]
    sp.run(cmd,check=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--pick',nargs='*',type=int);ap.add_argument('--section');ap.add_argument('--all',action='store_true');args=ap.parse_args()
    shots=f.load_edit(b/'edit/plan.json')
    paths=[];proof=[]
    for i,row in enumerate(shots,1):
        if not args.all and row['orig'] not in (args.pick or []):continue
        p=paint(i,row);paths.append(p)
        proof.append(dict(i=i,start=row['at'],length=row['frames'],original=row['orig'],content=f.sha256(p)))
    if args.section:mux(paths,tmp/(args.section+'.mp4'))
    if args.all:
        assert sum(r['length']for r in proof)==7200
        save(b/'evidence/assembly.json',proof)
        mux(paths,b/'outputs/velocity.mp4',b/'sound/program.m4a')

"""Conform the film at 24 fps. Cache keyed by the take, crop, grade, type and all cue positions."""
from pathlib import Path
from functools import lru_cache
import json, hashlib, subprocess as sp, sys, os, time, math
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import cv2
cv2.setNumThreads(1)
here=Path(__file__).resolve().parent
root=here.parents[1]
tmp=root/'.runtime/redline'
cache=tmp/'conform'
cache.mkdir(exist_ok=True)
out=here/'outputs'
cuts=json.loads((here/'edit.json').read_text())
voice=here/'logs/dialogue.json'
lines=json.loads(voice.read_text()) if voice.exists() else []
W,H=1920,900
FF=['ffmpeg','-hide_banner','-loglevel','error','-y','-nostdin','-filter_threads','2','-threads','2']
col=['-color_primaries','bt709','-colorspace','bt709','-color_trc','bt709']
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def nframes(p):
    return int(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames','-of','csv=p=0',p]))
def grade(n):
    if n in [33,72]:
        return 'eq=contrast=1.035:saturation=0.56:brightness=0.008,colorbalance=rm=0.032:bm=-0.032:rh=0.031:bh=-0.045:pl=0,noise=c0s=6:c0f=t+u:c0_seed=451'
    if n in [26,28,27,39,87,88,90]:
        return 'curves=all=0/0 0.25/0.18 0.5/0.33 0.8/0.53 1/0.75,eq=contrast=1.025:saturation=0.79,colorbalance=rs=-0.016:bs=0.013:rm=-0.046:bm=0.052:rh=-0.03:bh=0.075'
    if n==30: return 'eq=saturation=0.84:brightness=-0.041,colorbalance=rs=-0.015:bs=0.035:bm=0.018:pl=0'
    if n in [31,32,34,35,36,37,38,76,89,96]:
        return 'eq=contrast=1.004:saturation=0.825:brightness=0.006,colorbalance=rs=-0.012:bs=0.028:rm=-0.012:bm=0.009:pl=0'
    if n in [81,83,77,79,80,95] or 54<=n<=70:
        return 'eq=contrast=1.014:saturation=0.845:brightness=-0.014,colorbalance=rs=-0.022:gs=0.003:bs=0.035:rm=0.01:bh=-0.029:pl=0'
    if n in [40,42,43,44,45,46,47,48,49,50,51,52,53]:
        return 'eq=contrast=1.005:saturation=0.884:brightness=-0.026,colorbalance=rs=-0.023:bs=0.024:rm=0.009:rh=0.021:bh=-0.024:pl=0'
    return 'eq=contrast=1.006:saturation=0.845:brightness=0.002,colorbalance=rs=-0.007:gs=0.007:bm=-0.010:rh=0.018:bh=-0.015:pl=0'
def events(c):
    a,b=c['at'],c['at']+c['frames']
    cues=[(23,116,'title','潮 汐 线'),(141,222,'loc','东港  /  车辆拍卖会      05:35'),
          (3310,3377,'loc','海底隧道      05:37'),(5548,5616,'loc','南港大桥      05:39'),
          (6288,6350,'loc','客运码头      05:39')]
    for ln in lines:
        text=ln['text'].rstrip('。').replace('。','   ').replace('，','  ')
        cues.append((round(ln['start']*24),round(ln['end']*24),'dialogue',text))
    return [e for e in cues if e[1]>a and e[0]<b]
@lru_cache(maxsize=6)
def mask(kind,words):
    fn='/System/Library/Fonts/Hiragino Sans GB.ttc'
    w,h,x,y={'title':(1200,254,360,310),'dialogue':(1520,104,200,753),'loc':(1040,96,74,68)}[kind]
    layer=Image.new('L',(w,h))
    ink=ImageDraw.Draw(layer)
    if kind=='title':
        ink.text((w/2,87),words,235,font=ImageFont.truetype(fn,94,index=2),anchor='mm')
        ink.text((w/2,184),'T   I   D   E   L   I   N   E',215,font=ImageFont.truetype(fn,25),anchor='mm')
    if kind=='dialogue':
        f=ImageFont.truetype(fn,43,index=2)
        assert ink.textlength(words,font=f)<w-32
        ink.text((w/2,h/2),words,247,font=f,anchor='mm')
    if kind=='loc':
        ink.rectangle((20,29,24,60),fill=232)
        ink.text((49,43),words,239,font=ImageFont.truetype(fn,30,index=2),anchor='lm')
    edge=layer.filter(ImageFilter.MaxFilter(5))
    outline=np.asarray(edge.filter(ImageFilter.GaussianBlur(.9)),dtype='f')*.71
    shadow=np.asarray(edge.filter(ImageFilter.GaussianBlur(5.8)),dtype='f')*.74
    alpha=np.asarray(layer,dtype='f')/255.
    ground=np.minimum((outline+shadow)/255.,.92)*(1.-alpha)
    op=alpha+ground
    value=alpha*236+ground*15
    return x,y,w,h,op,value,cv2.resize(op,(w//2,h//2),interpolation=cv2.INTER_AREA)
def stamp(frame,layer,blend):
    x,y,w,h,op,value,chroma=layer
    yframe=frame[:W*H].reshape(H,W)[y:y+h,x:x+w]
    yframe[:]=np.rint(yframe*(1.-op*blend)+value*blend)
    uv=frame[W*H:].reshape(2,H//2,W//2)[:,y//2:(y+h)//2,x//2:(x+w)//2]
    uv[:]=np.rint(uv*(1.-chroma*blend)+128.*chroma*blend)
def conform(c):
    name=c['take'];src=out/'takes'/(name+'.mp4')
    if not src.exists():return None
    receipt=json.loads((here/'logs'/(name+'.json')).read_text())
    sha=digest(src)
    assert receipt['sha256']==sha,name
    a,n,w=c['first'],c['frames'],c['width']
    vf=f'trim=start_frame={a}:end_frame={a+n},settb=1/24,setpts=N,crop={w}:{w*15//32}:{(1344-w)//2}:{c["top"]},'
    if c["number"] in (31,36): vf+='hflip,'
    vf+=grade(c['number'])+',scale=1920:900:flags=lanczos+accurate_rnd:out_color_matrix=bt709,setsar=1,format=yuv420p,unsharp=5:5:0.16:3:3:0,noise=c0s=2:c0f=t+u:c0_seed=619'
    if c['at']==0:vf+=',fade=t=in:nb_frames=16'
    if c['at']+n==7200:vf+=f',fade=t=out:start_frame={n-22}:nb_frames=22'
    cues=events(c)
    key=hashlib.sha256(json.dumps([c,sha,cues,vf,digest(Path(__file__))],ensure_ascii=False).encode()).hexdigest()[:16]
    result=cache/f'{name}-{key}.mp4'
    if result.exists() and nframes(result)==n:return result
    print(name,'@',c['at'],flush=True)
    tmpfile=result.with_suffix('.partial.mp4')
    dec=sp.Popen([*FF,'-i',src,'-an','-vf',vf,'-threads','1','-f','rawvideo','-pix_fmt','yuv420p','pipe:1'],stdout=sp.PIPE)
    enc=sp.Popen([*FF,'-f','rawvideo','-pix_fmt','yuv420p','-s','1920x900','-r','24','-i','pipe:0','-an','-c:v','libx264','-threads','3','-preset','veryfast','-crf','14','-pix_fmt','yuv420p',*col,'-map_metadata','-1',tmpfile],stdin=sp.PIPE)
    try:
        for i in range(n):
            f=c['at']+i
            buf=dec.stdout.read(W*H*3//2)
            assert len(buf)==W*H*3//2,(name,i)
            active=[s for s in cues if s[0]<=f<s[1]]
            if active:
                frame=np.frombuffer(buf,dtype='u1').copy()
                for start,end,kind,label in active:
                    fade={'title':14,'dialogue':2,'loc':6}[kind]
                    stamp(frame,mask(kind,label),min(1.,(f-start+1)/fade,(end-f)/fade))
                buf=memoryview(frame)
            enc.stdin.write(buf)
    finally:
        dec.stdout.close()
        enc.stdin.close()
        s1=dec.wait();s2=enc.wait()
    assert not s1 and not s2 and nframes(tmpfile)==n
    tmpfile.replace(result)
    return result
def main():
    t=time.monotonic()
    selected=cuts
    if len(sys.argv)>2:selected=[c for c in cuts if c['number'] in set(map(int,sys.argv[2:]))]
    paths=[conform(c) for c in selected]
    print('segments',len(paths)-paths.count(None),'missing',[c['number'] for c,p in zip(selected,paths) if not p],round(time.monotonic()-t,2),flush=True)
    if sys.argv[1]=='assemble':
        assert all(paths) and len(paths)==len(cuts) and len(lines)>0
        manifest=tmp/'join.txt'
        manifest.write_text(''.join("file '"+str(p)+"'\n" for p in paths))
        sp.run([*FF,'-f','concat','-safe','0','-i',manifest,'-i',tmp/'mix.wav','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart','-metadata','title=潮汐线  •  TIDELINE',out/'film.mp4'],check=True)
        assert nframes(out/'film.mp4')==7200
        sp.run([*FF,'-i',out/'film.mp4','-vf','scale=1280:600:flags=lanczos','-c:v','libx264','-threads','3','-preset','veryfast','-crf','18','-pix_fmt','yuv420p',*col,'-c:a','copy','-movflags','+faststart',out/'film-screen.mp4'],check=True)
if __name__=='__main__':main()

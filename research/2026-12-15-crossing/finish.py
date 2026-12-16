"""Conform actual camera frames to the second script. No frame holds or speed ramps."""
from pathlib import Path
import os, json, hashlib, importlib.util, sys, re, time, subprocess as sp
base=Path(__file__).resolve().parent
repo=base.parents[1]
src=base.parent/'2026-12-15-redline'
script=base.parent/'2026-12-15-continuity'
tmp=repo/'.runtime/crossing'
cache=tmp/'conform'
cache.mkdir(exist_ok=True,parents=True)
out=base/'outputs'
spec=importlib.util.spec_from_file_location('redline',src/'finish.py')
film=importlib.util.module_from_spec(spec)
spec.loader.exec_module(film)
FF=film.FF
def seconds(x):
    h,m,t=re.split(':',x)
    return 3600*int(h)+60*int(m)+float(t.replace(',','.'))
def captions():
    captions=[]
    for block in (script/'outputs/readthrough.srt').read_text().strip().split('\n\n'):
        num,when,line=block.splitlines()
        a,b=map(seconds,when.split(' --> '))
        label,words=line.split('：',1)
        if label=='父' and a<150:words='〔车内〕  '+words
        if label=='灰' and 145<a<152:words='〔维修席〕  '+words
        captions.append((round(a*24),round(b*24),'dialogue',words.rstrip('。').replace('。','   ').replace('，','  ')))
    return captions
cues=captions()+[(14,114,'title','潮 汐 线'),(125,212,'loc','东库拍卖厅     05:35'),
    (74*24,77*24,'loc','集装箱外环'),(83*24+1,87*24-8,'loc','铁路货场'),
    (127*24,130*24+8,'loc','海底隧道     05:37'),(143*24,147*24,'loc','三年前    /    车内录音'),
    (177*24,180*24+10,'loc','吊机西口'),(222*24,225*24,'loc','南港大桥'),
    (257*24,260*24+8,'loc','三号跳板     05:39'),(280*24,284*24,'loc','三年前    /    发车前')]
cuts=json.loads((base/'edit.json').read_text())
def render(c,clean=False):
    path=repo/c['source']
    if not path.exists():return
    start,n,w,clock=c['first'],c['frames'],c['width'],c['at']
    sha=film.digest(path)
    if c['kind']!='comp':
        meta=path.parents[2]/'logs'/(path.stem+'.json')
        assert json.loads(meta.read_text())['sha256']==sha,path
    number=c['grade']
    height=692 if c['take']=='junction-b' else w*15//32
    vf=f'trim=start_frame={start}:end_frame={start+n},settb=1/24,setpts=N,crop={w}:{height}:{c["left"]}:{c["top"]},'
    if c['flip']:vf+='hflip,'
    vf+=film.grade(number)+',scale=1920:900:flags=lanczos+accurate_rnd:out_color_matrix=bt709,setsar=1,format=yuv420p,unsharp=5:5:0.16:3:3:0,noise=c0s=2:c0f=t+u:c0_seed=619'
    if not clock: vf+=',fade=t=in:nb_frames=14'
    if clock+n==7200:vf+=f',fade=t=out:start_frame={n-24}:nb_frames=24'
    events=[e for e in cues if e[1]>clock and e[0]<clock+n] if not clean else []
    key=hashlib.sha256(json.dumps([c,sha,events,vf,film.digest(Path(__file__)),film.digest(src/'finish.py')]).encode()).hexdigest()[:16]
    dest=cache/f"{clock}-{key}.mp4"
    if dest.exists() and film.nframes(dest)==n:return dest
    assert start+n<=film.nframes(path),(path,start,n)
    print(clock,c['take'],flush=True)
    partial=dest.with_suffix('.tmp.mp4')
    dec=sp.Popen([*FF,'-i',path,'-an','-vf',vf,'-threads','1','-f','rawvideo','-pix_fmt','yuv420p','pipe:1'],stdout=sp.PIPE)
    enc=sp.Popen([*FF,'-f','rawvideo','-pix_fmt','yuv420p','-s','1920x900','-r','24','-i','pipe:0','-an','-c:v','libx264','-threads','3','-preset','veryfast','-crf','14','-pix_fmt','yuv420p',*film.col,'-map_metadata','-1',partial],stdin=sp.PIPE)
    try:
        size=1920*900*3//2
        for i in range(n):
            frame=clock+i
            buf=dec.stdout.read(size)
            assert len(buf)==size,(path,i)
            active=[s for s in events if s[0]<=frame<s[1]]
            if active:
                buf=film.np.frombuffer(buf,dtype='u1').copy()
                for a,b,k,txt in active:
                    fade={'title':14,'dialogue':2,'loc':6}[k]
                    film.stamp(buf,film.mask(k,txt),min(1.,(frame-a+1)/fade,(b-frame)/fade))
            enc.stdin.write(buf)
    finally:
        dec.stdout.close()
        enc.stdin.close()
        r1,r2=dec.wait(),enc.wait()
    assert r1==r2==0 and film.nframes(partial)==n,(r1,r2,partial)
    partial.replace(dest)
    return dest
def assemble(name,a,b,clean=False):
    selected=[c for c in cuts if a*24<=c['at']<b*24]
    assert sum(c['frames'] for c in selected)==(b-a)*24
    paths=[render(c,clean) for c in selected]
    missing=[c['take'] for c,f in zip(selected,paths) if not f]
    if missing:
        print('Awaiting',missing)
        return False
    manifest=tmp/(name+'.ffconcat')
    manifest.write_text(''.join("file '"+str(p)+"'\n" for p in paths))
    video=out/(name+'.mp4')
    args=['-map','0:v:0','-an'] if clean else ['-ss',str(a),'-t',str(b-a),'-i',out/'mix.wav','-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','256k','-ar','48000']
    sp.run([*FF,'-f','concat','-safe','0','-i',manifest,*args,'-c:v','copy','-movflags','+faststart','-metadata','title=潮汐线    TIDELINE    II',video],check=True)
    assert film.nframes(video)==(b-a)*24
    return True
if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='draft':
        for c in cuts:render(c)
    if mode=='focus':assert assemble('passage',51,87)
    if mode=='silent':assert assemble('silent',51,87,True)
    if mode=='bridge':assert assemble('bridge',222,253)
    if mode=='film':assert assemble('tideline-ii',0,300)

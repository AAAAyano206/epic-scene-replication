"""Dialogue, car tracks and intercut timing. Source audio remains local."""
from pathlib import Path
import json
import sys
import hashlib
import subprocess
import os
import wave
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
import numpy as np
from scipy import signal
here=Path(__file__).resolve().parents[1]
scratch=here.parents[1]/'.runtime/redline'
rate=48000
length=rate*300
rng=np.random.default_rng(261215)
spots = [
(1,8.00),(2,15.65),(3,22.55),(4,27.55),(5,31.40),(6,35.42),(7,39.85),(8,44.05),
(9,50.00),(10,55.95),(11,60.35),(12,66.93),(13,76.04),(14,79.39),(15,81.16),
(16,83.14),(17,90.20),(18,105.90),(19,113.12),(20,122.55),
(21,130.30),(22,134.42),(23,139.50),(24,148.90),(25,155.82),(26,158.73),
(27,162.08),(28,165.62),(29,169.21),(30,172.74),(31,176.96),(32,181.25),
(33,185.20),(34,191.40),(35,211.80),(36,218.45),(37,224.70),(38,229.67),
(39,242.43),(40,246.70),(41,259.34),(42,275.38),(43,278.83),(44,284.44),(45,290.38),(46,296.33)]
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(path,filters='anull'):
    raw=subprocess.check_output(['ffmpeg','-nostdin','-loglevel','error','-threads','1','-i',str(path),'-vn','-af',filters,'-ar',str(rate),'-ac','1','-f','f32le','-'])
    return np.frombuffer(raw,dtype='<f4').copy()
def db(v):return 10**(v/20)
def gain(x,target,maxgain=28):
    rms=np.sqrt(np.mean(x**2)+1e-12)
    return x*min(db(maxgain),db(target)/rms)
def filt(x,lo,hi):
    return signal.sosfilt(signal.butter(3,(lo,hi),fs=rate,btype='bandpass',output='sos'),x).astype('f')
def env(x,fadein,fadeout):
    for n,a in [(fadein,x),(fadeout,x[::-1])]:
        n=min(len(x),int(n*rate))
        if n:a[:n]*=np.sin(np.linspace(0,np.pi*.5,n))**2
    return x
def put(x,start,pan=0):
    begin=round(start*rate)
    take=x[max(0,-begin):min(len(x),length-begin)]
    mix[max(0,begin):max(0,begin)+len(take)] += take[:,None]*np.sqrt(np.array([1-pan,1+pan],dtype='f'))
def save(name):
    peak=0
    with wave.open(str(scratch/(name+'.wav')),'wb') as w:
        w.setparams((2,2,rate,0,'NONE',''))
        for index in range(0,length,rate*2):
            buf=mix[index:index+rate*2]
            peak=max(peak,np.max(abs(buf)))
            pcm=np.clip(np.tanh(buf*1.15)/1.15,-1,1)
            w.writeframesraw(np.int16(pcm*32767).tobytes())
    print(name, 'peak before compression',float(peak),flush=True)
def tc(t):
    ms=round(1000*t)
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
def dialogue(path):
    lines={int(i):(c,txt) for i,c,txt in [l.split('\t') for l in (here/'story/lines.tsv').read_text().splitlines()]}
    cues=[]
    for j,(num,at) in enumerate(spots):
        who,txt=lines[num]
        src=path/f'{num:02}.wav'
        last=spots[j+1][1] if j+1<len(spots) else 299.60
        x=read(src)
        v=np.flatnonzero(abs(x)>max(0.001,0.018*max(abs(x))))
        assert len(v)
        head=max(0,int(v[0]-.045*rate));tail=min(len(x),int(v[-1]+.085*rate))
        x=x[head:tail]
        ratio=max(1,len(x)/rate/(last-at-.23))
        if ratio>1.004:
            x=read(src,f'aresample={rate},atrim=start_sample={head}:end_sample={tail},atempo={min(1.24,ratio):.5f}')
        if len(x)/rate>last-at-.1:print('overlap',num,len(x)/rate,last-at)
        radio=num not in [1,2,5,6,18,20,23,24,28,32,40,42,44,45,46]
        tape=num in (25,26,27,43)
        if radio:
            x=filt(x,210 if not tape else 255,5050 if not tape else 3600)
            x=np.tanh(gain(x,-11)*1.35)
            x+=rng.normal(0,0.006 if not tape else .013,size=len(x)).astype('f')
            click=env(filt(rng.standard_normal(int(.07*rate)).astype('f'),770,5520),.002,.060)
            put(click*.090,at-.07)
            put(click[::-1]*.056,at+len(x)/rate-.01)
        else:
            x=filt(x,95,13300)
        x=gain(env(x,.013,.030),-16.3 if tape else -16.8)
        pan={'grey':.105,'blue':-.102,'yellow':.12,'red':0,'dad':0}[who]
        put(x,at,pan)
        put(x*.062,at+.035,-pan)
        put(x*.031,at+.075,pan)
        t1=min(last-.14,at+max(1.45,len(x)/rate+.16,len(txt)*.162))
        cues.append(dict(id=num,who=who,start=at,end=round(t1,3),seconds=round(len(x)/rate,3),speed=round(min(ratio,1.24),4),text=txt,sha256=sha(src)))
    assert max(q['start']+q['seconds']-q['end'] for q in cues)<.125
    (here/'logs/dialogue.json').write_text(json.dumps(cues,indent=2,ensure_ascii=False)+'\n')
    (here/'outputs/film-zh.srt').write_text(''.join(f"{i+1}\n{tc(q['start'])} --> {tc(q['end'])}\n{q['text']}\n\n" for i,q in enumerate(cues)))
    save('dialogue')
def production():
    rows=json.loads((here/'edit.json').read_text())
    patch={}
    if (here/'story/sound-patch.json').exists():patch=json.loads((here/'story/sound-patch.json').read_text())
    for item in rows:
        n=item['number']; k=item['audio'];s=item['first'];dur=item['frames']*2000;at=item['at']/24
        level=-21.2
        if at<44 or at>270 or n in [64,79]:level=-29
        if n in (6,13,15,18,21,24,32,34,37,44,50,52,56,67,81,83,84):level-=3
        if n in [46,47,60]:level=-17.2
        if n in [9,10,14,25,30,38,55,58,63]:level=-19.0
        if n in [48]:level=-27
        if str(n) in patch:k,s,level=patch[str(n)]
        if not k:continue
        if "--rough" in sys.argv and not (here/"outputs/takes"/(k+".mp4")).exists(): continue
        x=read(here/'outputs/takes'/(k+'.mp4'))
        head=max(0,min(s*2000,len(x)-dur));end=head+dur
        ramp=min(round(.108*rate),head)
        trail=min(round(.174*rate),len(x)-end)
        x=x[head-ramp:end+trail]
        x=gain(filt(x,38,14900),level)
        env(x,ramp/rate+.022,trail/rate+.028)
        side=rng.uniform(-.135,.135) if n not in (46,47) else .045
        put(x,at-ramp/rate,side)
        put(x*.12,at-ramp/rate+.018,-side*2)
    for start,stop,level in [(0,46,-45),(46,138,-38),(138,176,-40),(176,198,-38),(206,211,-44),(213,266,-39),(266,299.5,-45)]:
        for pos in range(start,int(stop),7):
            sec=min(7.50,stop-pos)
            x=rng.standard_normal(round(sec*rate)).astype('f')
            x=gain(filt(x,65,865),level)
            put(env(x,.45,.51),pos,rng.uniform(-.2,.2))
    for t,decay,level in [(46,.55,-21),(94,.7,-20),(139,.8,-21),(160.69,.36,-18),(200.61,.93,-12),(204.11,.57,-15),(205.46,.53,-16),(252.86,.6,-21)]:
        ti=np.arange(int(2*decay*rate))/rate
        burst=np.sin(2*np.pi*(38*ti+5*(1-np.exp(-ti*19))))*np.exp(-ti*5/decay)
        put(env(np.float32(burst)*db(level),.004,.04),t)
    save('production')
if __name__=='__main__':
    mix=np.zeros((length,2),dtype='f')
    if sys.argv[1]=='production': production()
    else: dialogue(Path(sys.argv[1]))

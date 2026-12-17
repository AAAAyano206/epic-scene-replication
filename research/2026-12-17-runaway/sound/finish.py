"""Spot in selected no-dialogue motor and strap sounds from this shoot, before mux."""
from pathlib import Path
import numpy as np
import json, subprocess as sp,hashlib
root=Path(__file__).resolve().parents[1]
out=root/'sound'/'outputs'
rate=48000
def source(path,chain='anull'):
    return np.frombuffer(sp.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),'-vn','-af',chain,'-ac','2','-ar',str(rate),'-f','f32le','-']),dtype='<f4').reshape(-1,2)
base=source(out/'mix.wav')
assert len(base)==30*rate
t=np.arange(len(base))/rate
stem=np.zeros_like(base)
def cue(clip,pos,src,dur,db,pan,high=75,low=5700):
    # Each insertion has an independent offset, fade and pan. No score from source clips.
    raw=source(root/'takes'/(clip+'.mp4'),f'highpass=f={high},lowpass=f={low}')
    s=round(src*rate)
    n=round(dur*rate)
    h=round(pos*rate)
    x=raw[s:s+n].mean(1)
    assert len(x)==n
    env=np.sin(np.pi*.5*np.minimum(1,np.minimum(np.arange(n)/(rate*.14),np.arange(n)[::-1]/(rate*.29))))**2
    ang=np.pi*.25*(1+np.linspace(pan[0],pan[1],n))
    y=(x*env*10**(db/20)/max(.014,np.sqrt(np.mean(x**2))))
    stem[h:h+n]+=y[:,None]*np.stack([np.cos(ang),np.sin(ang)],axis=1)
cue('harbour',.03,.02,2.49,-33,(-.15,.05),150,3350)
cue('strap',1.86,0,2.43,-27,(-.42,-.1),180,7000)
cue('drop',4.12,.1,2.4,-31,(.05,.36),88,2250)
cue('roll',6.15,.36,2.34,-31,(-.55,.58),95,3100)
cue('driver',8.08,.23,2.5,-36,(0,.1))
cue('sprint',9.66,.06,2.57,-22,(-.55,.26),115,5700)
cue('wheel',11.50,.23,1.49,-26,(-.48,.58),150,5000)
cue('race',12.55,.05,2.92,-24,(-.42,.31),130,5100)
cue('bus',15.12,.02,2.51,-34,(-.25,-.1),90,3000)
cue('brake',18.11,.10,1.21,-31,(-.18,.23),235,4900)
cue('pass',19.38,.43,3.0,-32,(-.83,.88),120,1950)
cue('bed',25.22,.42,2.92,-34,(.48,.1),200,5100)
# Keep the initial release audible without a loud air burst over the empty final frame.
atten=1-.58*np.clip((t-27.38)/.5,0,1)
mix=base*atten[:,None]+stem
mix*=min(1,.82/np.max(np.abs(mix)))
def write(path,val):
    sp.run(['ffmpeg','-y','-loglevel','error','-f','f32le','-ar',str(rate),'-ac','2','-i','-','-c:a','flac','-sample_fmt','s32',str(path)],input=val.astype('<f4').tobytes(),check=True)
write(out/'stem-foley.flac',stem)
track=out/'print.flac'
write(track,mix)
assert len(source(track))==len(base)
report=sp.run(['ffmpeg','-nostdin','-hide_banner','-i',str(track),'-af','loudnorm=print_format=json','-f','null','-'],stderr=sp.PIPE,check=True).stderr.decode()
data=json.loads(report[report.rfind('{'):report.rfind('}')+1])
res={k:v for k,v in data.items() if k.startswith('input_')}
res.update(frames=len(base)//2000,samples=len(base),sha256=hashlib.sha256(track.read_bytes()).hexdigest())
print(res)
assert float(res['input_tp'])<=-1 and -20<float(res['input_i'])<-13
(root/'evidence'/'print.json').write_text(json.dumps(res,indent=2)+'\n')

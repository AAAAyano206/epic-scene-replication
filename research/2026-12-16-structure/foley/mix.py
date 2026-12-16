"""Restore physical spot sounds at the actual edit frames. Work one interval at a time."""
from pathlib import Path
import os,sys,subprocess as sp,numpy as np,json,hashlib,csv
from scipy import signal
d=Path(__file__).resolve().parent;w=d.parent;root=w.parents[1];orig=w/'sound/outputs'
sys.path.insert(0,str(w/'sound'))
import build as sound
sound.OUTPUTS=d
R=48000;rng=np.random.default_rng(9142026)
scratch=root/'.runtime/structure9/foley';scratch.mkdir(exist_ok=True,parents=True)
ff=['ffmpeg','-nostdin','-v','error','-threads','1','-filter_threads','1','-filter_complex_threads','1','-y']
meta=[]
def decode(p,at=0,dur=300,channels=2,af='anull'):
 return np.frombuffer(sp.check_output(ff+['-ss',str(at),'-t',str(dur),'-i',str(p),'-af',af,'-ar',str(R),'-ac',str(channels),'-f','f32le','-']),'<f4').reshape(-1,channels).copy()
def export(p,a):
 sp.run(ff+['-f','f32le','-ar',str(R),'-ac','2','-i','-','-c:a','flac','-sample_fmt','s32',str(p)],input=np.asarray(a,'<f4').tobytes(),check=True)
def filt(a,f,typ='lowpass',n=3):
 return signal.sosfilt(signal.butter(n,f,typ,fs=R,output='sos'),a).astype('f')
def unit(a):
 return a/max(1e-9,np.sqrt(np.mean(a*a)))
def noise(dur,lo,hi):
 return unit(filt(rng.standard_normal(round(dur*R)).astype('f'),[lo,hi],'bandpass'))
def sec(a):return np.arange(len(a),dtype='f')/R
def fade(a,t1=.005,t2=.02):
 t=sec(a);return a*np.minimum(1,t/t1).clip(0,1)*np.minimum(1,(len(a)/R-t)/t2).clip(0,1)
def speed(a,rate):
 return np.interp(np.arange(0,len(a)-1,rate),np.arange(len(a)),a).astype('f')
def db(g):return 10**(g/20)
def soundfile(name,h):
 p=root/'.runtime/impact/sound'/(name+'.mp3')
 assert sound.sha256(p)==h
 return decode(p,channels=1,af='highpass=f=35,lowpass=f=13800')[:,0]
cr=soundfile('crash','6587ffc83281ecea17bf41a37e461c93d73424b478759e78dad35d71310823da')
rev=soundfile('rev','057e4a3990606ea5bda7302f2ae5f0f05c15b4276c2fe0910c26b3f26df744ea')
def excerpt(a,s,e,rate=1.):return speed(a[round(s*R):round(e*R)],rate)
events={r['cue']:int(r['frame'])/24 for r in csv.DictReader((w.parent/'2026-12-16-impact/sound/cues.tsv').open(),delimiter='\t')}
def patch(left,right,kind):
 track=np.zeros((round((right-left)*R),2),'f')
 def add(a,at,level,p=0,q=None,room=0):
  n=round((at-left)*R);a=a[:len(track)-n];assert n>=0 and len(a)
  arc=np.linspace(p,q if q!=None else p,len(a),dtype='f')
  v=a*db(level);track[n:n+len(v),0]+=v*np.sqrt(1-arc);track[n:n+len(v),1]+=v*np.sqrt(1+arc)
  if room:
   for dt,g,pan in [(.042,-13,-.67),(.069,-16,.65),(.116,-19,-.26),(.185,-23,.33),(.271,-27,.85)]:
    add(filt(a,2450),at+dt,level+g+room,pan)
 def body(t,mag,pan):
  # Very short broad transient, then heavily damped body and suspension bands.
  for lo,hi,life,g in [(39,93,.152,0),(88,210,.112,-2.8),(215,630,.073,-6),(780,3600,.023,-7)]:
   r=noise(life*5,lo,hi);add(fade(r*np.exp(-sec(r)/life),.002,.025),t,mag+g,pan)
  for idx in range(8):
   u=noise(.12,97,1850);add(fade(u*np.exp(-sec(u)/.022),.0008,.015),t+.026+idx*.025+rng.uniform(0,.021),mag-9-idx*.74,pan+rng.uniform(-.14,.14))
 def rub(t,span,lev,p,q):
  a=noise(span,94,960);b=noise(span,1200,6900);u=sec(a)
  coarse=np.interp(u,np.arange(0,span+.05,.041),rng.uniform(.05,1.,len(np.arange(0,span+.05,.041))))
  fine=np.interp(u,np.arange(0,span+.01,.005),rng.uniform(.08,1.,len(np.arange(0,span+.01,.005))))
  raw=fade((.89*a+.35*b)*coarse*fine,.016,span*.48)
  # Spaces between scrapes and loose fragments are irregular, never a repeating oscillator.
  add(unit(raw),t,lev,p,q,room=-3)
  if span>1:
   scrape=noise(span,78,660);add(fade(scrape,.072,span*.67),t,lev-3,p,q)
  for i in range(round(span*4)):
   at=rng.uniform(.025,span*.94);z=rng.uniform(.82,3.81);a=excerpt(cr,z,z+.27,rng.uniform(.58,1.26))
   a=fade(a[:round(R*rng.uniform(.037,.157))],.002,.021)
   add(unit(filt(a,rng.uniform(1400,5900))),t+at,lev+rng.uniform(-15,-6)-at/span*9,p+(q-p)*at/span)
 def bed():
  dur=right-left
  for a,b,level,pan in [(44,145,-29,-.12),(121,860,-34,.22),(1450,7600,-41,-.22),(490,5600,-43,.71)]:
   n=noise(dur,a,b);t=sec(n)
   env=np.interp(t,np.arange(0,dur+.4,.29),rng.uniform(.55,1,len(np.arange(0,dur+.4,.29))))
   if kind=='roll':env*=np.interp(t+left,[left,198.4,200.2,201.85,202.8,206.15,208.9,right],[.9,1.,.83,1.,.42,.75,.25,.23])
   add(n*env,left,level,pan)
 bed()
 if kind=='rail':
  add(fade(excerpt(rev,2.7,6.8,1.02),.26,1.2),left,-7,.22,.73)
  add(fade(excerpt(cr,.013,.396,.55),.075,.26),126.2,-9,.62,.81)
  rub(126.09,1.48,-34,.31,.74)
 if kind=='red':
  a=events['tunnel-scrape'];b=events['mirror-break']
  add(fade(excerpt(rev,1.16,4.62,.93),.26,.65),left,-12,.82,-.65)
  body(a,-22,.56);rub(a+.026,1.24,-24,.56,-.54)
  add(fade(excerpt(cr,2.28,3.48,1.17),.006,.18),b-.064,-3,.34,.45,room=-1)
  body(b,-18,.34)
 if kind=='roll':
  squeeze=events['side-squeeze'];curb=events['roll-curb-contact'];side=events['roll-side-impact'];roof=events['roll-roof-impact']
  add(fade(excerpt(rev,1.26,5.97,.92),.24,.88),left,-10,-.62,.08)
  body(squeeze,-19,.09);rub(squeeze+.015,2.36,-26,.04,.58)
  add(fade(excerpt(cr,.039,.391,.74),.056,.21),squeeze+.23,-13,-.27,.1)
  add(fade(excerpt(rev,1.8,5.72,1.1),.38,.74),194.65,-10,.04,.51)
  fly=fade(excerpt(rev,2.32,4.21,1.04),.21,.72)
  add(fly,198.15,-4,-.85,.93)
  air=noise(1.23,230,3900);add(air*np.exp(-((sec(air)-.58)/.25)**2),198.34,-22,-.84,.81)
  add(fade(excerpt(rev,.12,2.01,.77),.29,.56),199.34,-7,-.28,.24)
  add(fade(excerpt(cr,0,.397,.75),.069,.18),curb-.25,-11,.15,.29)
  body(curb,-13,.22);rub(curb+.016,.49,-26,.22,.38)
  # Main recorded onset is 0.4 s in the cue. Isolate the impact, no earlier tyre squeal.
  add(fade(excerpt(cr,.395,2.11,.96),.002,.35),side-.008,-4.6,.04,-.22,room=-1)
  body(side,-12.7,.06);rub(side+.024,1.63,-25,.17,-.34)
  add(fade(excerpt(cr,2.21,4.20,1.07),.09,.37),side+.43,-4,-.21,.35)
  add(fade(filt(excerpt(cr,.395,1.72,.705),5400),.001,.33),roof-.009,-5.6,-.16,.09,room=-.2)
  body(roof,-11.2,-.14);rub(roof+.035,2.72,-24.7,-.22,-.01)
  add(fade(excerpt(cr,1.14,3.96,.88),.11,.63),roof+.082,-3.5,-.2,.21)
  body(roof+.37,-22,.1)
  add(fade(excerpt(cr,3.63,4.27,1.25),.011,.14),roof+2.09,-1,.56)
 track=.86*np.tanh(track/.86)
 prev=decode(orig/'effects.flac',left,right-left)[:len(track)];assert len(prev)==len(track)
 wet=fade(np.ones(len(prev),'f'),.285,.352)[:,None]
 y=prev*(1-wet)+track*wet
 out=d/(kind+'.flac');export(out,y)
 meta.append(dict(name=kind,start=left,end=right,sha256=sound.sha256(out)))
def build():
 for a,b,k in [(125.52,129.83,'rail'),(169.30,173.91,'red'),(191.63,210.45,'roll')]:patch(a,b,k)
 (d/'patches.json').write_text(json.dumps(dict(rng=9142026,marks=events,changes=meta),indent=1)+'\n')
def join():
 manifest=json.loads((d/'patches.json').read_text())['changes']
 start=0;files=[];cmd=[];filters=[]
 for row in manifest+[dict(start=300)]:
  end=row['start'];tag=f's{len(files)}'
  cmd+=['-ss',str(start),'-t',str(round(end-start,5)),'-i',str(orig/'effects.flac')]
  files.append(f'[{len(files)}:a]')
  if end!=300:
   cmd+=['-i',str(d/(row['name']+'.flac'))];files.append(f'[{len(files)}:a]');start=row['end']
 fx=scratch/'effects.flac'
 sp.run(ff+cmd+['-filter_complex',''.join(files)+f'concat=n={len(files)}:v=0:a=1,atrim=end_sample=14400000[out]','-map','[out]','-c:a','flac',str(fx)],check=True)
 sound.OUTPUTS=scratch
 m=sound.render_mix(orig/'dialogue.wav',orig/'voice-space.flac',orig/'music.flac',fx)
 assert abs(sound.duration(m)-300)<1e-5
 out=d/'program.m4a'
 sp.run(ff+['-i',str(m),'-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart',str(out)],check=True)
 stats={n:dict(sha256=sound.sha256(p),loudness=sound.loudness(p))for n,p in [('mix',m),('aac',out)]}
 (d/'stats.json').write_text(json.dumps(stats,indent=1)+'\n')
if __name__=='__main__':
 build()
 if '--patch' not in sys.argv:join()

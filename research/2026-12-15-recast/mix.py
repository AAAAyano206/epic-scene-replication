"""Dialogue, room acoustics and score. Runs offline against locally retained takes."""
from pathlib import Path
import sys,os,json,csv,wave,subprocess as sp,hashlib,time
b=Path(__file__).resolve().parent
root=b.parents[1]; u=root/'.runtime/recast'; out=b/'outputs'
sys.path.insert(0,str(b.parent/'2026-12-15-blackbox/sound'))
import render as fx
import numpy as np
R=48000; rate=24000
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def db(x):return 10**(x/20.)
def wavefile(y,p,n=rate):
 with wave.open(str(p),'wb') as w:
  w.setparams((1,2,n,0,'NONE',''));w.writeframes((np.clip(y,-.999,.999)*32767).astype('<i2').tobytes())
def trim(y,maxpause):
 # Trim only long silences. Preserve inhalations, fricatives and consonant releases.
 N=rate//100
 energy=np.sqrt(np.mean(y[:(len(y)//N)*N].reshape(-1,N)**2,axis=1))
 ok=energy>max(energy.max()*.009,.00035)
 a,z=np.where(ok)[0][[0,-1]]
 i=max(0,(a-4)*N);ret=[]
 for t,e in zip(np.flatnonzero(ok[:-1]&~ok[1:])+1,np.flatnonzero(~ok[:-1]&ok[1:])[int(not ok[0]):]+1):
  if e-t>maxpause+3:
   left=(t+maxpause//2)*N; right=(e-maxpause//2)*N
   x=y[i:left].copy();x[-N:]*=np.linspace(1,0,N);ret.append(x)
   i=right;y[i:i+N]*=np.linspace(0,1,N)
 ret.append(y[i:(z+10)*N])
 return np.concatenate(ret)
def prep(y,n,space,seconds,role):
 N=240
 y=trim(y,56 if n in (1,2,6,33,55) else 37)
 if len(y)/rate>seconds+.04:y=trim(y,26)
 # Use a consistent vocal register for each character, leaving the emotional contour intact.
 color={'红':.91,'父':.955,'灰':.95,'蓝':.975,'黄':1.005,'记者':.96,'拍卖师':1.}.get(role,1.0)
 if n in (3,):color=.927
 y=fx.resample_pitch(y,color)
 t=max(1.,len(y)/rate/(seconds-.03))
 if t>1.135: print('LONG',n,round(t,2))
 assert t<1.29,(n,t)
 # Slightly darker recording of the old race radio and less treble on the two-way radios.
 eq={'helmet':'highpass=f=145,lowpass=f=6300,equalizer=f=450:t=q:w=1:g=1.4','radio':'highpass=f=220,lowpass=f=6400,equalizer=f=1650:t=q:w=1.4:g=1.3','pa':'highpass=f=195,lowpass=f=4750','tape':'highpass=f=190,lowpass=f=5200','live':'highpass=f=115,lowpass=f=11200','close':'highpass=f=75,lowpass=f=11100'}[space]
 filt=eq+',acompressor=threshold=-20dB:ratio=2:attack=8:release=105:makeup=1.0dB'
 if t>1.001:filt+=f',atempo={t:.5f}'
 x=sp.check_output([*fx.FFMPEG,'-f','f32le','-ar',str(rate),'-ac','1','-i','-','-af',filt,'-ar',str(R),'-f','f32le','-'],input=y.astype('<f4').tobytes())
 y=np.frombuffer(x,dtype='<f4').copy()
 M=R//50
 rms=np.sqrt(np.mean(y[:(len(y)//M)*M].reshape(-1,M)**2,axis=1))
 gain=min(db(-3)/np.max(np.abs(y)),db(-17.9)/np.percentile(rms,82))
 y=fx.fade(y*gain,.005,.024)
 return y,round(t,4)
def source(code):
 folder={'a':'audition','r':'retakes','s':'retakes','d':'performances','t':'second','u':'radio','v':'radio','w':'radio','m':'reset','n':'reset'}[code[0]]
 p=u/folder/(code+'.wav')
 rec=json.loads(p.with_suffix('.json').read_text())
 assert sha(p)==rec['sha256'] and rec['rate']==rate
 with wave.open(str(p)) as f:y=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32)/32768
 return y,rec
def dialogue():
 selections={int(x[1:]):x for x in 'r01 r02 r03 r06 v10 t16 u18 r20 t23 t24 r26 u27 r29 r30 r31 u33 u39 t44 u45 t53 s54 t55'.split()}
 selections[32]='a5'
 selections.update({int(x[1:]): x for x in 'n02 m03 n30 m41 m08 m13 m19 m20 m22 m29 m33 m43 m47 m51'.split()})
 schedule=list(csv.DictReader((b/'session.tsv').open(),delimiter='\t'))
 dry=fx.Stage(u/'dry.f32');ambi=fx.Stage(u/'ambi.f32')
 rng=np.random.default_rng(781)
 decl=[];cues=[]
 pans={'红':-.045,'黄':-.225,'灰':.13,'拍卖师':.075,'父':-.04,'蓝':.23,'记者':.02}
 for row in schedule:
  n=int(row['id'][1:]);code=selections.get(n,row['id'])
  role=row['role'];a=float(row['start']);z=float(row['end'])
  if n==1:a=.57
  if n==2:a=4.03;z=6.07
  if n==3:a=6.12
  if n==8:a=28.;z=30.77
  if n==10:a=35.1
  if n==13:a=45.04;z=47.91
  if n==29:a=135.85;z=139.6
  if n==23:a=100.44
  if n==40:a=209.23
  if n==55:a=295.97
  if n in (4,5):space='pa'
  elif n in (1,2,3):space='helmet'
  elif n in (30,31,32):space='tape'
  elif n in (53,54):space='live'
  elif n in (10,16,18,21,22,24,25,26,28,34,37,39,41,44,45,46,47,49):space='radio'
  else:space='close'
  y,meta=source(code); text=meta['spoken']
  mono,t=prep(y,n,space,z-a,role)
  assert a+len(mono)/R<=z+.06,(n,len(mono)/R)
  gain={1:-.7,3:1.25,4:-1.35,5:-.9,6:-.75,9:.65,16:.3,26:1.15,30:.55,31:.45,32:.5,34:.75,38:.8,39:1.3,40:1,53:.65,54:.7,55:-1.7}.get(n,0)
  dry.add(mono,a,gain,pans[role])
  for dt,gv in {'pa':[(.043,-12),(.088,-16),(.129,-21),(.186,-24),(.264,-27)],'close':[(.016,-23),(.036,-27)],'radio':[(.024,-25)],'tape':[(.017,-24)],'helmet':[(.009,-21)],'live':[(.04,-29)]}[space]:
   ambi.add(mono,a+dt,gain+gv,-pans[role]+rng.uniform(-.22,.22))
  if space=='radio' and n in (10,16,25,34,41,46,49):
   ambi.add(fx.radio_click(rng),a-.065,-33,pans[role])
  if n in (1,3):
   s=291.98 if n==1 else 278.01
   extra=mono
   if n==3:extra=mono[:round(R*3.05)]
   dry.add(extra,s,-1 if n==1 else 0,0.)
   if n==1:
    for off in [.064,.107,.181,.294]:ambi.add(mono,s+off,-16-off*25,.19)
   cues.append([s,round(min(s+len(extra)/R+.12,s+3.09),3),role,text])
  end=round(min(z,max(a+1.,a+len(mono)/R+.16)),3)
  cues.append([a,end,role,text])
  decl.append(dict(n=n,code=code,role=role,voice=meta['speaker'],start=a,length=round(len(mono)/R,4),space=space,tempo=t,sha256=meta['sha256']))
 cues.sort()
 for a,z in zip(cues,cues[1:]):assert a[1]<=z[0],(a,z)
 with (b/'captions.tsv').open('w') as f:
  w=csv.writer(f,delimiter='\t',lineterminator='\n')
  w.writerow('start end role text'.split());w.writerows(cues)
 def stamp(s):
  n=round(s*1000)
  return f'00:{n//60000:02d}:{n//1000%60:02d},{n%1000:03d}'
 (out/'recast.srt').write_text(''.join(f'{i}\n{stamp(a)} --> {stamp(z)}\n{text}\n\n' for i,(a,z,r,text) in enumerate(cues,1)))
 for st,name,dest in [(dry,'dry',out/'dialogue.wav'),(ambi,'ambi',u/'room.wav')]:
  print(name,fx.write_stage(st,dest));st.close();(u/(name+'.f32')).unlink()
 (b/'logs/lineup.json').write_text(json.dumps(decl,indent=2,ensure_ascii=False)+'\n')
def mix():
 # Build from separate dialogue, early reflections, music and the new production bus.
 opts=fx.score_automation()+",volume=-3.0dB,volume=-6dB:enable='between(t,0,12)+between(t,20,54)+between(t,139,161)+between(t,278,300)'"
 graph=(f"[0:a]{opts}[mus];"
 "[2:a]asplit=3[ds][dp][d];"
 "[mus][ds]sidechaincompress=threshold=0.009:ratio=7:attack=8:release=440[score];"
 "[1:a]volume=0.9dB,highpass=f=28[car];"
 "[car][dp]sidechaincompress=threshold=0.013:ratio=4:attack=6:release=280[prod];"
 "[d]volume=2.4dB[voice];"
 "[score][prod][voice][3:a]amix=inputs=4:normalize=0:dropout_transition=0,"
 "loudnorm=I=-16.6:LRA=13:TP=-1.5,alimiter=limit=0.855:attack=4:release=85:level=false:latency=true,"
 "atrim=0:300,afade=t=in:d=0.12,afade=t=out:st=299:d=1[mix]")
 sources=[fx.SCORE,u/'production.wav',out/'dialogue.wav',u/'room.wav']
 sp.run([*fx.FFMPEG,'-y',*[x for p in sources for x in ('-i',p)],'-filter_complex',graph,'-map','[mix]','-ac','2','-ar','48000','-c:a','pcm_s24le',out/'mix.wav'],check=True)
 data=dict(sources={p.name:sha(p) for p in sources},seconds=fx.media_duration(out/'mix.wav'),sha256=sha(out/'mix.wav'),**fx.loudness(out/'mix.wav'))
 print(data); assert abs(data['seconds']-300)<.001 and data['true_peak_dbtp']<-.8
 (b/'logs/mix.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':
 dialogue()
 if 'dry' not in sys.argv:mix()

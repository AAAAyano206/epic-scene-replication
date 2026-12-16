"""Move recorded dialogue and reverb by an integer number of samples. Rebuild the squeeze cue."""
from pathlib import Path
import json,sys,subprocess as sp,numpy as np,hashlib
here=Path(__file__).resolve().parent;w=here.parent;prior=w.parent/'2026-12-16-structure';root=w.parents[1]
sys.path.insert(0,str(prior/'foley'))
import mix as fx
s=fx.sound
cache=root/'.runtime/contact10/audio';cache.mkdir(exist_ok=True,parents=True)
R=48000
def shift(d):
 # The two isolated dialogue recordings leave enough space before and after for their radio tails.
 a=fx.decode(d,190.,10.5)
 assert a.shape==(504000,2)
 b=np.zeros_like(a);record=[]
 for orig,duration,target,lo,hi in [(193.54,2.031,4610,193.43,196.51),(196.91,1.432,4666,196.80,199.65)]:
  shift=round(orig*R)-target*2000
  v=a[round((lo-190)*R):round((hi-190)*R)]
  at=round((lo-190)*R)-shift;assert at>0 and at+len(v)<len(a)
  b[at:at+len(v)]+=v
  record.append([orig,target,shift,duration])
  a[round((lo-190)*R):round((hi-190)*R)]=0
 assert np.max(np.abs(a))<.0001
 mid=cache/('adjusted-'+d.stem+'.flac')
 fx.export(mid,b)
 return mid,record
def replace(source,mid,start,end,name):
 out=cache/(name+'.flac')
 inputs=['-t',str(start),'-i',str(source),'-i',str(mid),'-ss',str(end),'-i',str(source)]
 sp.run(fx.ff+inputs+['-filter_complex','[0:a][1:a][2:a]concat=n=3:v=0:a=1,atrim=end_sample=14400000[m]','-map','[m]','-c:a','flac','-sample_fmt','s32',str(out)],check=True)
 return out
def process():
 cap=(prior/'sound/captions.tsv').read_text().replace('193.54\t195.571','192.083333\t194.114333').replace('196.91\t198.342','194.416667\t195.848667')
 assert '192.083333' in cap and '194.416667' in cap
 (here/'captions.tsv').write_text(cap)
 stems=[]
 for n in ['dialogue.wav','voice-space.flac']:
  d=fx.orig/n;local,info=shift(d)
  stems.append(replace(d,local,190,200.5,d.stem))
 # Preserve the original train and tunnel edits. Only the pre-roll section of roll.flac is replaced.
 ff=fx.ff
 def patch():
  worker=cache/'rebuilt';worker.mkdir(exist_ok=True)
  fx.d=worker
  # The preceding cues consume their original RNG sequences.
  fx.patch(125.52,129.83,'rail')
  fx.patch(169.30,173.91,'red')
  fx.patch(191.63,210.45,'roll')
  a=fx.decode(prior/'foley/roll.flac',0,18.82)
  b=fx.decode(worker/'roll.flac',0,18.82)
  alpha=np.clip((np.arange(len(b))/R-4.70)/.35,0,1)[:,None]
  roll=here/'roll.flac';fx.export(roll,b*(1.-alpha)+a*alpha)
  return roll
 # Install the revision in a private copy of the original foley function. Assert source matches first.
 import inspect
 source=inspect.getsource(fx.patch)
 target='body(squeeze,-19,.09);rub(squeeze+.015,2.36,-26,.04,.58)'
 assert target in source
 impulses=json.loads((w/'physics/summary.json').read_text())['contact_intervals_substep']
 hit,bump=[(4602/24+e['begin_s'],e['end_s']-e['begin_s'])for e in impulses]
 fx.hit,fx.bump=hit,bump
 source=source.replace(target,'body(hit[0],-18,.09);rub(hit[0],hit[1],-25,.04,.27);rub(bump[0],bump[1],-30,.12,.33)')
 source=source.replace('squeeze+.23,-13','squeeze+.03,-15')
 exec(compile(source,'squeeze_recut','exec'),vars(fx))
 roll=patch()
 patchlog=json.loads((prior/'foley/patches.json').read_text())['changes']
 t=0.;inputs=[];labels=[]
 for item in patchlog+[dict(start=300.)]:
  stop=item['start'];inputs.extend(['-ss',str(t),'-t',str(round(stop-t,6)),'-i',str(fx.orig/'effects.flac')]);labels.append(f'[{len(labels)}:a]')
  if stop==300:break
  src=roll if item['name']=='roll' else prior/'foley'/(item['name']+'.flac')
  inputs.extend(['-i',str(src)]);labels.append(f'[{len(labels)}:a]');t=item['end']
 effects=cache/'effects.flac'
 sp.run(ff+inputs+['-filter_complex',''.join(labels)+'concat=n=7:v=0:a=1,atrim=end_sample=14400000[out]','-map','[out]','-c:a','flac',str(effects)],check=True)
 s.OUTPUTS=cache
 m=s.render_mix(*stems,fx.orig/'music.flac',effects)
 # Sidechain compression under dialogue masked both impacts in the first print.
 # Restore the front edge and two short rubbing transients only, in a separate post-dialogue bus.
 out=here/'program.m4a'
 m=restore(m,hit,bump)
 sp.run(ff+['-i',str(m),'-c:a','aac','-b:a','256k','-ar',str(R),'-movflags','+faststart',str(out)],check=True)
 assert abs(s.duration(out)-300)<.0001
 stats=dict(shift_from_seconds_to_frames_by_samples=info,hit_time_duration=hit,second_touch_time_duration=bump,sha256=s.sha256(out),duration=s.duration(out),loudness=s.loudness(out))
 (here/'cues.json').write_text(json.dumps(stats,indent=1)+'\n')
 print(stats,flush=True)
def restore(m,hit,bump):
 bus=np.zeros((R*2,2),'f')
 for j,(cue,duration) in enumerate([hit,bump]):
  n=round((cue-192)*R)
  length=round((duration+.121)*R)
  x=np.arange(length)/R
  a=fx.excerpt(fx.cr,.046 if j==0 else .17,.85,.82 if j==0 else 1.12)[:length]
  metal=fx.unit(fx.filt(a,[140,8200],'bandpass'))*np.exp(-x/(.205 if not j else .088))
  pulse=np.sin(6.283185*(86*x-64*x*x))*np.exp(-x/.068)
  signal=fx.fade(.192*metal+.223*pulse,.002,.062)*(1. if not j else .58)
  bus[n:n+length]+=signal[:,None]*np.array([1.05,.83] if not j else [.76,1.0])
 fx.export(here/'touch.flac',bus)
 out=cache/'screen.wav'
 sp.run(fx.ff+['-i',str(m),'-i',str(here/'touch.flac'),'-filter_complex','[1:a]adelay=9216000S:all=1[b];[0:a][b]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84:attack=3:release=90:level=false:latency=true,atrim=end_sample=14400000[a]','-map','[a]','-c:a','pcm_s24le',str(out)],check=True)
 return out
if __name__=='__main__':
 if '--print' in sys.argv:
  m=restore(cache/'mix.wav',(192.744583333,.311666667),(193.237083333,.088333334))
  out=here/'program.m4a'
  sp.run(fx.ff+['-i',str(m),'-c:a','aac','-b:a','256k','-ar',str(R),'-movflags','+faststart',str(out)],check=True)
  p=here/'cues.json';j=json.loads(p.read_text());j.update(sha256=s.sha256(out),duration=s.duration(out),loudness=s.loudness(out))
  p.write_text(json.dumps(j,indent=1)+'\n')
 else:process()

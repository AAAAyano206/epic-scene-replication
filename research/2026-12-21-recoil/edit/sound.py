"""Score, Foley, radio and space. Dialogue timings are anchored to selected pictures."""
from sequence import *
import subprocess as sp,numpy as np,copy,hashlib
sys.path.insert(0,str(X/'sound'))
import build as s
F=s.RATE
def t(key):
 if isinstance(key,str):
  name,_,off=key.partition('@')
  return (frame(name)+int(off or 0))/24
 return key
def rms(x):return np.sqrt(np.mean(x**2)+1.e-12)
def envelope(offsets,n):
 return np.interp(np.arange(n)/F,[t(k)for k,g in offsets],[g for k,g in offsets]).astype('f')[:,None]
def radio(c):
 role=c['role'];p=PREV/'radio/audio'/(c['id']+'.wav')
 y=s.decode_audio(p)
 lo,hi,pan={'patrol':(275,3530,-.075),'command':(350,3230,.09),'partner':(215,4300,-.15),'driver':(155,5800,.14)}[role]
 y=s.lowpass(y,hi)-s.lowpass(y,lo)
 y=np.tanh(.36*y/rms(y));y*=.106/rms(y)
 rng=np.random.default_rng(5567+int(c['id'][1:]))
 z=np.zeros(len(y)+9000);z[2600:2600+len(y)]=y;z[3550:3550+len(y)]+=.062*y
 hiss=rng.normal(0,1,len(z));hiss=s.lowpass(hiss,5000)-s.lowpass(hiss,480)
 z+=hiss*.006
 for pos in (150,len(y)+3400):z[pos:pos+1700]+=hiss[pos:pos+1700]*.108*np.exp(-np.arange(1700)/510)
 z[:100]*=np.linspace(0,1,100);z[-3700:]*=np.linspace(1,0,3700)
 return z[:,None]*np.array([1-pan,1+pan])
def main():
 rows_=rows();duration=rows_[-1]['last']/24
 marks=json.loads((D/'edit/impacts.json').read_text())
 track=json.loads((D/'edit/track.json').read_text())
 def beat(shot,offset):
  r=next(r for r in rows_ if r['key']==shot)
  assert 0<=offset<r['end']-r['first'],(shot,offset)
  return (r['start']+offset)/24
 hit,lift,land=[beat('hit',marks[event]) for event in ['contact','lift','roof']]
 free=beat('free',track['release']+1)
 drop=[beat('free',x)for x in marks['ground']]
 samples,_=s.load_samples()
 a=s.Renderer(duration,904481,samples);N=a.length
 data=json.loads((X/'sound/timeline.json').read_text())
 orig={e['id']:e for e in data['events']}
 def add(key,start,end=None,gain=0):
  e=copy.deepcopy(orig[key])
  b=t(start)
  if 'end' in e:
   last=t(end);assert last>b,(key,start,end)
   def point(y):return b+(y-e['start'])*(last-b)/(e['end']-e['start'])
   for k in ['pan_times','presence_times','key_times']:
    if k in e:e[k]=[point(x)for x in e[k]]
   if 'activity_windows'in e:e['activity_windows']=[[point(x)for x in w]for w in e['activity_windows']]
   e['end']=last
  e['start']=b;e['gain_db']+=gain
  a.render_event(e)
 add('wet-city-bed',0,duration,-2)
 add('yellow-pickup','driver','found',-4)
 add('blue-pickup','tire','found',-5)
 add('vault-and-twin-cables','clasp',free,-4)
 add('rear-wheel-water','tire','clasp',-16)
 add('tow-clasp-closeup','clasp@4',gain=-4)
 add('twin-cable-load','bait@8',gain=-6)
 add('police-pass-one','turn','pass@13',-4)
 add('police-pass-two','pass@18','pass@49',-5)
 add('rear-police','turn','wheel',-1)
 add('light-body-scrape','pinch@15','pinch@60',3)
 add('hood-fold','pinch@24',gain=-7)
 add('blue-drift','wheel','split@25',-3)
 add('twin-cable-load','split@15',gain=-4)
 add('second-vault-swing','split@38','sign@13',-2)
 add('barrel-tumble-one','sign@13',gain=-1)
 add('hood-fold','sign@29',gain=-1)
 add('first-debris-fall','sign@19',hit+.15,0)
 add('vault-door-impact',hit,gain=1)
 add('hood-fold',hit+.135,gain=1)
 add('police-rollover',lift,gain=-1)
 add('hood-fold',beat('hit',marks['side']),gain=-2)
 add('light-body-scrape',beat('hit',marks['side']),land+.07,-3)
 add('rollover-side-scrape',land+.03,min(beat('hit',marks['stopped']),t('lead')-.02),-1)
 add('roof-ground-impact',land,gain=-4)
 add('glass-ground-land',land+.08,min(land+1.09,t('lead')+.1),-3)
 add('escape-sparks','lead@3',min(t('lead')+1.95,t('free')),-8)
 add('escape-cable-strain',free-.36,gain=-6)
 add('tow-clasp-closeup',free,gain=-12)
 add('first-debris-fall',min(drop),min(max(drop)+.55,t('found')),-18)
 add('rear-police','found','inside',-12)
 # Give the cab, the empty strongroom and the reveal different acoustic space.
 for key in ['tire','bait','head','pinch','split','lead']:
  r=next(i for i in rows_ if i['key']==key)
  a.h3_segment({'source':str(path(r)),'source_in':r['first']/24,'timeline_start':r['start']/24,'duration':(r['end']-r['first'])/24,'gain_db':-20,'pan':.03,'lowpass_hz':2240})
 score=data['score'];stops=[0,'driver','bait','pass','mirror','wheel','split','hit','lead','free','out',duration]
 for j,sec in enumerate(score['sections']):
  sec.update(start=t(stops[j]),end=t(stops[j+1]))
 score['accent_times']=[t(key)for key in ['clasp','bait','turn','pinch@21','split','sign@13',hit,land,free,'cash']]
 a.render_score(score,gain_db=-12)
 a.apply_cabin_windows([dict(data['mix']['cabin_windows'][0],start=t(shot),end=t(end))for shot,end in [('driver','tire'),('wheel','split')]])
 for key in ['sign@13',hit,land,free]:
  a.apply_duck_windows([dict(data['mix']['duck_windows'][0],start=t(key)-.125,end=t(key)-.003,gain_db=-9)])
 bed=np.zeros((N,2),'f')
 for key,wave in a.stems.items():
  if key=='score':wave*=envelope([(0,.34),('driver',.46),('bait',1),('lead',1),('free',.65),('found',.1),('empty',.02),('out',.05),('cash',1.1),(duration,.6)],N)
  if key in ['vehicles','tow']:wave*=envelope([(0,0),('driver',0),('tire',1),('turn',1),('pass',.17),('mirror',1),('hit',1),('lead',.66),('free',.65),('found',0)],N)
  bed+=wave
 # Light curb strike followed by force-dependent shudders as each rail loads.
 w=np.load(D/'solve/world.npz')
 reaction=w['roof_reaction'].max(axis=1)
 peaks=[(i,float(reaction[i]))for i in range(1,len(reaction)-1) if reaction[i]>18000 and reaction[i-1]<reaction[i]>=reaction[i+1]]
 sounds=[(int(w['ledger'][:,1].argmax()),35500.)]+peaks
 (D/'evidence/reactions.json').write_text(json.dumps(sounds)+'\n')
 for i,force in sounds:
  clock=round((t('hit')+i/120)*F);tt=np.arange(round(F*.51))/F
  weight=min(1.,force/95000.)
  low=np.sin(2*np.pi*(51*tt+1.9*(1.-np.exp(-29*tt))))*np.exp(-tt*9.2)
  bang=low+.38*s.spectral_noise(a.rng,len(tt),71,313,-.54)*np.exp(-tt*15)
  bang*=np.minimum(tt*325.,1.)
  bed[clock:clock+len(bang)]+=s.pan_stereo(bang,.18)*(.16*weight)
 # Low mechanical latch, second ringing metal transient in the open vault.
 for tag,source,pitch,amp in [('inside@-7','metal_cold',.59,.053),('inside@-2','metal_short',.54,.038)]:
  z=s.pitch_sample(samples[source],pitch);idx=round(F*t(tag))
  bed[idx:idx+len(z)]+=z[:,None]*amp/rms(z)
 # Two pins on the same sample. Each ring touches and rebounds at its own solver time.
 for i,pan in enumerate([-.57,.57]):
  for time,source,pitch,amp in [(free,'metal_short',1.29-.18*i,.033),(drop[i],'metal_cold',.94-.13*i,.024),(drop[i]+.13,'metal_short',1.34-.17*i,.011)]:
   z=s.pitch_sample(samples[source],pitch);idx=round(F*time)
   bed[idx:idx+len(z)]+=s.pan_stereo(z,pan)*amp/rms(z)
  # Drag the rings over the wet surface after the first bounce.
  start=round((drop[i]+.075)*F);n=round(min(1.52,t('found')-drop[i]-.1)*F)
  tt=np.arange(n)/F
  drag=s.spectral_noise(a.rng,n,480,5750,-.46)
  drag*=.48+.19*np.sin(76*tt)+.14*np.sin(61*tt)+.11*np.sin(191*tt)
  drag*=s.envelope(n,.025,.33)*np.exp(-tt*1.54)
  bed[start:start+n]+=s.pan_stereo(drag,pan)*.012/rms(drag)
 # The short yelp travels with the overturning unit. Its pitch falls as the roof hits.
 start=round((hit-.24)*F);n=round((land-hit+.38)*F)
 tt=np.arange(n)/F
 tone=605+248*np.sin(2*np.pi*.87*tt)-145*tt/tt[-1]
 phase=np.cumsum(2*np.pi*tone/F)
 yelp=(np.sin(phase)+.19*np.sin(phase*2))*s.envelope(n,.21,.16)
 bed[start:start+n]+=np.column_stack([yelp*(1-tt/tt[-1]*.6),yelp*(.57+.64*tt/tt[-1])])*.014
 # A quiet van idling at the checkpoint returns under the cargo reveal.
 for first,last,pitch,volume in [(0,t('driver'),30,.026),(t('pass'),t('mirror'),36,.026),(t('out'),duration,42,.037)]:
  start=round(first*F);n=round((last-first)*F)
  tt=np.arange(n)/F;speed=pitch*(1+.027*np.sin(8*tt)+.016*np.sin(3.6*tt))
  cycle=np.cumsum(2*np.pi*speed/F)
  engine=np.sin(2*cycle)+.32*np.sin(4*cycle+.5)+.15*np.sin(7*cycle)
  engine+=s.spectral_noise(a.rng,n,90,400,-1)*.31
  bed[start:start+n]+=s.pan_stereo(engine*s.envelope(n,.13,.34),-.06)*volume
 # A syncopated low-string pulse accelerates under the chase and stops with the release.
 clock=t('tire');step=0
 while clock<free-.2:
  hz=[73.42,73.42,110,73.42,87.3,73.42,69.3,65.41][step%8]
  start=round(clock*F);n=round(F*.27);tt=np.arange(n)/F
  phase=2*np.pi*hz*tt
  pulse=sum(np.sin(phase*k)*v for k,v in [(1,1),(2,.51),(3,.33),(4,.14),(6,.1)])
  pulse*=np.exp(-tt*14)*s.envelope(n,.008,.09)
  bed[start:start+n]+=s.pan_stereo(pulse,(-1)**step*.22)*(.051 if step%4==0 else .031)
  clock+=float(np.interp(clock,[t('tire'),t('mirror'),t('split'),t('hit'),t('lead')],[.33,.266,.22,.204,.261]))*(2 if step%8 in [1,6]else 1)
  step+=1
 bed*=.094/rms(bed)
 dx=np.zeros_like(bed)
 prev=0
 for c in cues():
  sound=radio(c);start=round(F*c['start']/24);assert start>=prev,(prev,c)
  prev=round(F*c['end']/24)
  dx[start:start+len(sound)]+=sound
  l=max(0,start-8600);h=min(N,start+len(sound)+7000)
  bed[l:h]*=np.interp(np.arange(l,h),[l,start,start+len(sound)-3700,h],[1,.345,.345,1]).astype('f')[:,None]
 buf=bed+dx
 buf[-38000:]*=np.linspace(1,0,38000)[:,None];buf[:6000]*=np.linspace(0,1,6000)[:,None]
 s.write_pcm32(Q/'mix.wav',np.tanh(buf*1.08))
 sp.run(['ffmpeg','-v','error','-y','-nostdin','-i',Q/'mix.wav','-af','loudnorm=I=-16:TP=-1.8:LRA=10','-ar','48000','-c:a','pcm_s24le',Q/'final.wav'],check=True)
 print('mix',N,duration)
if __name__=='__main__':main()

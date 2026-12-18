"""Render original dialogue-free chase music and stereo effects, in 5 s blocks."""
from pathlib import Path
import os, sys, subprocess as sp, json, hashlib, math, argparse
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'
import numpy as np
D=Path(__file__).resolve().parent
R=D.parents[2]
W=R/'.runtime/harbor/editorial'
W.mkdir(exist_ok=True,parents=True)
S=48000
TAU=math.tau
FF=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-threads','1','-filter_threads','1','-filter_complex_threads','1']
parser=argparse.ArgumentParser()
parser.add_argument('--first',type=float,default=52.1666667)
parser.add_argument('--second',type=float,default=53.0583333)
args=parser.parse_args()
assert 46<args.first<args.second<61
# The two contact times are provisional unless supplied by the new solver.
T1,T2=215+args.first,215+args.second
if args.first>56:
    D=D/'conform'
    D.mkdir(exist_ok=True)
    W=W/'conform'
    W.mkdir(exist_ok=True)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
recordings={}
hashes={}
for p in sorted((R/'research/2026-12-16-keel/sound/samples').glob('recorded-*.ogg')):
    checks=(R/'research/2026-12-17-switchyard/sound/SOURCES.md').read_text()
    hashes[p.name]=sha(p)
    assert hashes[p.name] in checks
    arr=np.frombuffer(sp.check_output(FF+['-i',str(p),'-ar',str(S),'-ac','1','-f','f32le','-']),'<f4')
    recordings[p.stem[9:]]=arr/max(0.05,np.max(np.abs(arr)))
def fade(t,a,b,r=.05):
    return np.clip(np.minimum((t-a)/r,(b-t)/r),0,1)**1.25
def band(rng,n,lo,hi):
    # Cascades of random trajectories, smoothed between control points.
    q=np.arange(n,dtype='f')
    def lp(h):
        stride=max(2,S/h*.55)
        pts=np.arange(0,n+stride*2,stride)
        return np.interp(q,pts,rng.standard_normal(len(pts))).astype('f')
    y=lp(hi)
    k=max(2,int(S/(lo*2)))
    z=np.cumsum(np.pad(y,(k//2,k-k//2)),dtype='f8')
    return y-((z[k:]-z[:-k])/k).astype('f')
def stereo(x,pan):
    return np.stack((x*np.sqrt(.5-.5*pan),x*np.sqrt(.5+.5*pan)),axis=1)
# Fine rhythmic grid, atmosphere and physical sound events are independent.
# bars: section in/out, BPM, bass pitch collection, energy, articulated layer.
sections=[
(0,18,84,[38,38,34,36],.43,0),(18,45,112,[38,38,36,33],.65,1),
(45,76,134,[38,39,38,34,36],.92,2),(76,93,151,[31,33,38,36],1.03,3),
(93,105,94,[34,33],.45,0),(105,126,122,[38,36,34,33],.9,2),
(126,141,143,[36,38,39,33],1.07,3),(141,154,75,[33,31,32],.42,0),
(154,165,105,[31,32,34],.62,1),(165,185,73,[31,34,38],.44,0),
(185,199,81,[36,38,36],.55,1),(199,215,121,[36,38,33,36],.77,2),
(215,226,112,[38,38,34,36],.71,1),(226,240,143,[38,39,38,34,33],1.05,3),
(240,248.3,83,[34,33,38],.47,0),(250.35,261,151,[38,36,34,33],1.04,3),
(261,266.8,163,[38,39,33,38],1.12,3),(270.6,275,92,[33,34],.5,0),
(275,285,86,[38,41,36,34],.59,1),(285,300,68,[38,34,36,38],.45,0)]
# Time, world action, intensity, pan. Contact events have their own transient design.
cues=[]
def cue(t,kind,amp=1,pan=0): cues.append((t,kind,amp,pan))
for t in [5.1,14.9,23.5,34.3,42.1,48.8,55.1,63.8,74.0,77.7,81.2,87.9,98.4,106.5,116,121.6,129,139,151.1,155.5,161.1,174,190.5,197.1,209,217.9,224.2,234.9,237.05,252.8,257.65,260,263.25,274.8,282,291]:
    cue(t,'pass',.64+(int(t)%4)*.12,(-1 if int(t)%2 else 1)*.88)
for t in [7.2,26,40.1,54.3,67.1,84.5,95.4,110,125,134.8,141.07,153.3,171,187.7,205.9,221.2,228.6,236.6,249.25,259.8,265.7,273.2,289.4]:
    cue(t,'tow',.78,.05)
for t in [29.8,43.5,57.6,70.1,83.5,117.8,130.3,144,157,177,203.7,219.1,229,254.6,261,271.3]:
    cue(t,'siren',.66,(-1 if int(t)%2 else 1)*.83)
for t in [36.1,58.4,66.4,80.7,91.9,114.3,132.4,140,155.2,195,226.4,229.9,233.2,260.7,264.5,269.2]:
    cue(t,'skid',.75,-.26)
for t,pan,amp in [(59.5,.56,.44),(87.85,-.52,.65),(90.4,.4,.48),(133.2,-.6,.63),(140.35,-.73,.73),(141.1,-.7,.3),(146.7,.57,.42),(159.4,.4,.53),(229.5,.54,.62),(230.35,.58,.36),(262.3,-.15,.38),(T1,.05,1.16),(T2,.58,1.26),(T2+.69,.1,.62),(T2+1.24,.67,.81),(T2+1.89,-.1,.49),(T2+2.32,.54,.35)]:
    cue(t,'impact',amp,pan)
for t,pan in [(87.97,-.52),(90.57,.4),(146.85,.6),(T1+.1,.04),(T2+.15,.62),(T2+1.27,.66)]:
    cue(t,'glass',.76,pan)
for t in [11.8,32.75,50.3,93.6,136,158,175.6,191.5,212.9,221.75,245,247.5,248.6,276.7,294.2]: cue(t,'fabric',.52,-.13)
# The cover is never opened, so there is no release or disconnect sample.
if args.first>56:
    sections=[(a if abs(a-270.6)>.001 else T2+.25,b if b!=266.8 else T1-.21,bpm,notes,weight,busy) for a,b,bpm,notes,weight,busy in sections]
    for t in [267.43,267.61,267.84]:
        cue(t,'impact',.22,.12)

    cue(272.56667,'glass',.74,.6)
cues.sort()
# No constant engine pitch. Rolling acceleration, throttle cut, downshift, near stop.
speed=[(0,.64),(7,.89),(14,.74),(26,.94),(34,.75),(42,.94),(48,.8),(57,.99),(61,.71),(73,.97),(81,.62),(87,1),(91,.58),(101,.8),(112,.92),(117,.65),(128,.96),(134,.73),(139,.93),(141,.39),(148,.54),(158,.95),(165,.6),(173,.5),(186,.64),(194,.72),(200,.83),(208,.97),(215,.78),(222,.96),(227,.67),(233,.92),(235,.83),(239,.98),(244,.66),(248,.67),(252,.93),(258,1),(262,.85),(266,.67),(269,.59),(273,.94),(277,1),(283,.72),(292,.38),(298,.2),(300,.09)]
cabin=[(9,13),(21,23.5),(31.8,35),(49.5,52),(72,74),(92,96),(108,110),(122,124),(134,137),(141.5,145.5),(150,152),(165,174),(178,182),(187,192),(200,202),(210,213),(220,223),(240,249.3),(257,258.6),(292,297)]
# Notes, percussion and string gestures are scheduled in absolute film time.
sounds=[]
for idx,(a,b,bpm,notes,weight,busy) in enumerate(sections):
    beat=60/bpm
    for j,bar in enumerate(np.arange(a,b,4*beat)):
        root=notes[j%len(notes)]
        for h,det,pan,amp in [(0,-.17,-.5,1),(7,.16,.2,.4),(12,.04,.6,.44),(14 if j%2 else 15,.11,-.3,.18)]:
            sounds.append((bar,min(b+.5,bar+4.9*beat),'bow',root+h+det,weight*amp,pan))
        if busy:
            for n in ([0,3,6] if busy<3 else [0,2,3,5,6,7]):
                t=bar+.5*n*beat
                if t<b:
                    tone=root+[0,0,12,7,0,0,-5,7][n]
                    sounds.append((t,t+.52,'pluck',tone,weight*(1 if n==0 else .68),.2*(-1)**n))
        if busy>=2:
            for n in [0,2.75,3.5]:
                t=bar+n*beat
                if t<b:sounds.append((t,t+.31,'drum',root,weight*(1 if n==0 else .62),-.09))
            if busy==3:
                for n in [1,3,6,10,13,15]:
                    t=bar+n*.25*beat
                    if t<b:sounds.append((t,t+.083,'tick',root,weight*.58,.55*(-1)**(j+n)))
        if j%2==0:
            for n,note in enumerate([19,22,21] if idx<16 else [19,22,26]):
                t=bar+n*.75*beat
                if t<b:sounds.append((t,t+1.8,'call',root+note,weight*(.54 if busy else .9),[-.43,.48,-.11][n]))
def schedule(arr,t,x,pan):
    off=int(round((t-start)*S))
    lo=max(0,-off)
    hi=min(len(x),len(arr)-off)
    if hi>lo:arr[lo+off:hi+off]+=stereo(x,pan)[lo:hi]
def playnote(which,rng,voice,pitch,gain,pan,t):
    h=440*2**((pitch-69)/12)
    z=TAU*h*t
    if voice=='bow':
        y=.66*np.sin(z+.036*np.sin(32*t))+.51*np.sin(1.0021*z+.9)+.23*np.sin(2*z+.2)+.14*np.sin(3.001*z)+.08*np.sin(5*z+.12*np.sin(24*t))
        y*=.044*fade(t,0,t[-1],min(t[-1]*.35,.9))*(.85+.15*np.sin(3.3*t))
    elif voice=='pluck':
        y=np.sin(z)+.46*np.sin(2*z+.3)+.35*np.sin(3*z+.18)+.11*np.sin(5.1*z)
        y*=.124*np.exp(-t*8)*fade(t,0,t[-1],.004)
    elif voice=='drum':
        y=.19*np.sin(TAU*(47*t+1.8*(1-np.exp(-t*53))))*np.exp(-t*13)
        y+=.067*band(rng,len(t),150,1900)*np.exp(-t*68)
    elif voice=='call':
        y=.036*(np.sin(z)+.64*np.sin(z*1.004+.05)+.2*np.sin(z*2.004)+.09*np.sin(z*4.21))*np.exp(-t*2.4)*fade(t,0,t[-1],.026)
    else:y=.044*band(rng,len(t),4000,8200)*np.exp(-t*74)
    return y*gain
def sample(rng,name,rate,weight,offset,pan):
    src=recordings[name]
    y=np.interp(np.arange(0,len(src)-1,rate),np.arange(len(src)),src)
    schedule(fx,when+offset,y*weight,pan)
def event(rng,k,g,p):
    l={'tow':1.22,'impact':1.78,'glass':2.25,'siren':4.9,'skid':1.7,'pass':1.46,'fabric':.44}[k]
    t=np.arange(round(l*S),dtype='f')/S
    x=t/l
    if k=='tow':
        y=.034*band(rng,len(t),200,2600)*np.exp(-t*4)
        for n in [71,117,348,499,595]:
            y+=.03*np.sin(TAU*n*(t+.005*np.exp(-27*t)))*np.exp(-5*t)
        sample(rng,'metal-cold',rng.uniform(.49,.69),.102*g,.036,p)
    elif k=='impact':
        # Separate laminated low-end hit, panel buckling, debris and distant slap.
        y=.49*np.sin(TAU*(32*t+1.44*(1-np.exp(-t*41))))*np.exp(-t*6.4)
        for f,loud,decay,lo in [(184,.33,6.6,36),(1234,.21,9,250),(6400,.17,21,1400)]:
            y+=loud*band(rng,len(t),lo,f)*np.exp(-t*decay)
        y+=.075*band(rng,len(t),180,3300)*np.exp(-2.7*t)
        sample(rng,'slam-heavy',rng.uniform(.48,.91),.56*g,0,p)
        for name,dt in [('metal-cold',.064),('metal-short',.193),('slam-heavy',.308),('metal-cold',.56)]:
            sample(rng,name,rng.uniform(.36,1.01),rng.uniform(.21,.43)*g*np.exp(-dt*2.1),dt,p*.8)
    elif k=='glass':
        y=.085*band(rng,len(t),2800,10600)*np.exp(-3.6*t)
        sample(rng,'glass-short',rng.uniform(.82,1.24),.23*g,0,p)
        sample(rng,'glass-tail',rng.uniform(.58,.86),.19*g,.17,p*.76)
        for j in range(14):
            sample(rng,'glass-short',rng.uniform(1.45,2.2),.036*g,rng.uniform(.27,1.48),rng.uniform(-.8,.82))
    elif k=='siren':
        env=np.sin(x*math.pi)**1.8
        w=TAU*np.cumsum(750+175*np.sin(4.45*t+g)+71*np.cos(math.pi*x),dtype='f8')/S
        y=.024*(np.sin(w)+.18*np.sin(2*w))*env
        p=p*np.cos(math.pi*x)
    elif k=='skid':
        w=TAU*np.cumsum(621+179*np.sin(3.24*t)+49*band(rng,len(t),.8,12),dtype='f8')/S
        y=(.026*np.sin(w)+.014*np.sin(w*1.067)+.054*band(rng,len(t),410,2900))*np.sin(x*math.pi)**2
    elif k=='pass':
        env=1/(1+((x-.48)*7.5)**2)
        w=TAU*np.cumsum(129+57*np.tanh((.49-x)*6),dtype='f8')/S
        y=(.13*band(rng,len(t),82,750)+.081*band(rng,len(t),740,6630)+.052*np.sin(w)+.042*np.sin(w*2.03))*env
        p=p*np.tanh((x-.48)*6)
    elif k=='fabric':y=.038*band(rng,len(t),240,2350)*np.sin(math.pi*x)**2
    schedule(fx,when,g*y*fade(t,0,l,.004),p)
# Persist two oscillator phases across boundaries. Crossfaded wind bursts have their
# own absolute start times, never a repeated block of an existing chase soundtrack.
phase=[0.,0.]
def block(start):
    global fx,when
    n=S*5
    tt=np.arange(n)/S+start
    music=np.zeros((n,2),'f')
    fx=np.zeros_like(music)
    for i,(a,b,k,tone,g,p) in enumerate(sounds):
        if b<=start or a>=start+5:continue
        t=np.arange(round((b-a)*S),dtype='f')/S
        y=playnote(music,np.random.default_rng(201912+i),k,tone,g,p,t)
        schedule(music,a,y,p)
    for i,(a,k,g,p) in enumerate(cues):
        if a+5<start or a>=start+5:continue
        when=a
        event(np.random.default_rng(24718+i),k,g,p)
    for a in range(2*math.floor((start-4)/2),start+5,2):
        if a+4<=start:continue
        rng=np.random.default_rng(81147+a)
        l=4*S
        e=np.sin(np.arange(l)*math.pi/l)
        for pan in [-.77,.77]:
            noise=.033*band(rng,l,54,270)+.021*band(rng,l,340,2800)+.009*band(rng,l,3500,8400)
            schedule(fx,a,noise*e,pan)
    v=np.interp(tt,*zip(*speed))
    for j in range(2):
        # Unequal engine orders with independent gear changes and load wobble.
        freq=(49+v*84+10*np.sin(tt*.71+j)+9*j+2.1*np.sin(tt*5.5+j))
        for a in np.arange(4+j*.6,300,6.61+j*.73):
            if start-2<a<start+5.6:freq-=23*np.exp(-((tt-a)/.27)**2)
        z=TAU*np.cumsum(freq)/S+phase[j]
        phase[j]=z[-1]%(2*TAU)
        y=.036*np.sin(z)+.023*np.sin(z*.5+.14)+.014*np.sin(2*z)+.006*np.sin(4*z+.24)+.009*np.sin(z*3)
        fx+=stereo(y*(.46+.64*v)*(.93+.07*np.sin(tt*15.8)),-.48 if not j else .48)
    for a,b in cabin:
        if a<start+5 and b>start:
            env=fade(tt,a,b,.18)
            fx*=1-.56*env[:,None]
            music*=1-.29*env[:,None]
    for a,b in [(247.4,250.4),(266.53,270.74),(276.52,278.34)]:
        music*=1-.94*fade(tt,a,b,.28)[:,None]
    for a in (T1,T2):
        fx*=1-.79*fade(tt,a-.2,a-.003,.065)[:,None]
    fadeall=fade(tt,0,300,.38)*np.interp(tt,[0,279,293,297,300],[1,1,.91,.78,0])
    fx*=fadeall[:,None]
    music*=fadeall[:,None]
    return (music,fx)
def export(name,seconds,wave):
    dst=W/(name+'.wav')
    raw=['-ar',str(S),'-ac','2','-f','f32le','-i',str(wave)]
    af='loudnorm=I=-16.5:TP=-2:LRA=12:print_format=json'
    def measure(cmd):
        r=sp.run(FF+['-loglevel','info']+cmd+['-af',af,'-f','null','-'],check=True,capture_output=True,text=True)
        return json.JSONDecoder().raw_decode(r.stderr[r.stderr.rindex('{'):])[0]
    probe=measure(raw)
    params=':'.join(f'measured_{key}={probe["input_"+key.lower()]}' for key in ('I','TP','LRA','thresh'))
    filt=af+':'+params+':offset='+probe['target_offset']+':linear=true,aresample=48000'
    sp.run(FF+raw+['-af',filt,'-c:a','pcm_s24le','-t',str(seconds),'-y',str(dst)],check=True)
    release=D/'outputs'/(name+'.m4a')
    release.parent.mkdir(exist_ok=True)
    sp.run(FF+['-i',str(dst),'-c:a','aac','-b:a','256k','-movflags','+faststart','-y',str(release)],check=True)
    stats=measure(['-i',str(release)])
    info=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=channels,sample_rate,duration','-of','json',str(release)]))['streams'][0]
    assert info['channels']==2 and info['sample_rate']=='48000' and abs(float(info['duration'])-seconds)<.024
    return dict(sha256=sha(release),**info,lufs=float(stats['input_i']),true_peak=float(stats['input_tp']),lra=float(stats['input_lra']))
if __name__=='__main__':
    meta={'samples':hashes,'events':cues,'sections':sections,'contact_seconds_64':[args.first,args.second],'outputs':{}}
    with (W/'main.raw').open('wb') as feature,(W/'short.raw').open('wb') as short:
        for start in range(0,300,5):
            music,fx=block(start)
            mix=music+fx
            feature.write(mix.astype('<f4').tobytes())
            if 215<=start<279:
                tt=np.arange(len(mix))/S+start
                short.write((mix[:min((279-start)*S,len(tt))]*fade(tt[:min((279-start)*S,len(tt))],215,279,.35)[:,None]).astype('<f4').tobytes())
    meta['outputs']['harbor-64']=export('harbor-64',64,W/'short.raw')
    print(meta['outputs']['harbor-64'],flush=True)
    meta['outputs']['harbor-300']=export('harbor-300',300,W/'main.raw')
    print(meta['outputs']['harbor-300'],flush=True)
    (D/'sound.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False)+'\n')
    for temp in ('main.raw','short.raw'):
        (W/temp).unlink(missing_ok=True)

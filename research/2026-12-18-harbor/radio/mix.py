"""Three independent voices, diegetic push-to-talk, no narration. Work in stereo at 48 kHz."""
from pathlib import Path
import numpy as np,json,csv,hashlib,subprocess as sp,sys
from scipy import signal
D=Path(__file__).resolve().parent;H=D.parent;W=H.parents[1]/'.runtime/harbor';A=W/'editorial/conform';sr=48000
FF=['ffmpeg','-v','error','-nostdin','-threads','1','-filter_threads','1']
def effect(x,kind,lo,hi):
    return signal.sosfilt(signal.butter(3,[lo,hi],btype=kind,fs=sr,output='sos'),x)
def rms(x):return np.sqrt(np.mean(x**2)+1e-12)
def sentence(row,folder):
    stem=row['id'];f=folder/(stem+'.wav');who=row['role']
    raw=sp.check_output(FF+['-i',str(f),'-ar','48000','-ac','1','-f','f32le','-'])
    x=np.frombuffer(raw,'<f4').astype('d')
    power=signal.fftconvolve(x*x,np.ones(864)/864,mode='same')
    ix=np.where(power>power.max()*.0014)[0]
    assert len(ix)>0
    x=x[max(0,ix[0]-1680):ix[-1]+3600]
    lo,hi={'dispatch':(415,3140),'yellow':(174,5550),'blue':(148,5090)}[who]
    x=effect(x,'bandpass',lo,hi)
    x=np.tanh(x/np.maximum(rms(x),.001)*.37)
    # A small amount of speaker reflection and a soft squelch at key-up.
    nc=len(x);rng=np.random.default_rng(7421+int(stem[1:]))
    z=np.zeros(nc+14800)
    z[3050:3050+nc]=x
    z[3820:3820+nc]+=.072*x
    z[4980:4980+nc]+=.039*x
    z*=10**((-18.8 if who!='dispatch' else -20.5)/20)/rms(x)
    hiss=effect(rng.normal(size=len(z)),'bandpass',365,5040)
    z+=hiss*(.004 if who=='dispatch' else .0018)
    for a in (800,nc+6300):
        z[a:a+3130]+=hiss[a:a+3130]*np.exp(-np.arange(3130)/520)*(.116 if who=='dispatch' else .051)
    z[:400]*=np.linspace(0,1,400);z[-2100:]*=np.linspace(1,0,2100)
    pan={'blue':-.14,'yellow':.14,'dispatch':.00}[who]
    return z[:,None]*np.array([1-pan,1+pan]),hashlib.sha256(f.read_bytes()).hexdigest()
def main(seconds,folder):
    rows=list(csv.DictReader((D/'lines.tsv').open(),delimiter='\t'))
    changes=json.loads((D/'adjust.json').read_text()) if (D/'adjust.json').exists() else {}
    n=seconds*sr
    out=A/f'radio-{seconds}.wav';tmp=out.with_suffix('.raw')
    bed=A/f'harbor-{seconds}.wav'
    sp.run(FF+['-i',str(bed),'-ar',str(sr),'-ac','2','-f','f32le','-y',str(tmp)],check=True)
    buf=np.memmap(tmp,dtype='<f4',mode='r+',shape=(n,2))
    offset=215 if seconds==64 else 0
    takes=[]
    end=0
    for row in rows:
        key=row['id']
        if changes.get(key)=='omit':continue
        t=float(changes.get(key,row['start']))-offset
        if t<0 or t>seconds:continue
        source=folder
        if key in ('r03','r06','r09','r15','r17','r21'):source=folder.parent/'second'
        if row['role']=='dispatch':source=folder.parent/'dispatch'
        row=json.loads((source/(key+'.json')).read_text())
        line,sha=sentence(row,source);a=round(t*sr);b=a+len(line)
        assert a>=end and b<n,(key,end/sr,t,b/sr)
        end=b
        start=max(0,a-8120);last=min(n,b+15400)
        db=8.25 if row['role']!='dispatch' else 6.2
        env=np.interp(np.arange(start,last),[start,a,b-5400,last],[0,1,1,0])
        buf[start:last]*=10**(-env[:,None]*db/20)
        buf[a:b]+=line
        takes.append(dict(key=key,voice=row['speaker'],seed=row['seed'],recording=source.name,role=row['role'],spoken=row['spoken'],time=round(a/sr,3),out=round(b/sr,3),source_sha256=sha))
    buf.flush();del buf
    sp.run(FF+['-f','f32le','-ar',str(sr),'-ac','2','-i',str(tmp),'-af','alimiter=limit=0.834:attack=4:release=65:level=0:latency=1','-c:a','pcm_s24le','-y',str(out)],check=True)
    tmp.unlink()
    (D/f'cue-{seconds}.json').write_text(json.dumps(takes,ensure_ascii=False,indent=2)+'\n')
    print(out,len(takes))
if __name__=='__main__':main(int(sys.argv[1]),D/'audio/raw')

"""Use only auditioned original H3 location sounds, preserving the independent radio."""
from pathlib import Path
import numpy as np,subprocess as sp,json,hashlib
from scipy import signal
H=Path(__file__).resolve().parents[1]
W=H.parents[1]/'.runtime/harbor/editorial/premiere'
base=W/'radio-300.wav';out=W/'feature.wav';tmp=W/'stereo.f32';fs=48000
ff=['ffmpeg','-y','-nostdin','-loglevel','error','-filter_threads','1','-threads','1']
sp.run(ff+['-i',str(base),'-f','f32le',str(tmp)],check=True)
mix=np.memmap(tmp,dtype='<f4',mode='r+',shape=(300*fs,2))
auditions=[
('h025',.38,2.92,4.63,.95,.021,-.27),
('h006',.9,3.37,14.68,1.03,.043,.6),
('h014',.01,2.78,33.43,1.01,.021,-.61),
('h029',.22,2.97,48.94,1.16,.031,-.15),
('h032',.15,2.02,59.14,1.1,.023,.63),
('h025',.77,3.88,69.11,.86,.032,-.38),
('h014',.67,3.26,74.33,.88,.028,.45),
('h031',.79,3.8,83.53,1.28,.05,-.48),
('h032',.36,3.62,85.15,.83,.026,.64),
('h006',.35,3.8,105.13,.82,.044,.35),
('h029',.65,3.99,112.37,.75,.019,-.22),
('h032',.58,3.91,139.3,1.34,.035,-.63),
('h006',.86,3.76,152.09,1.16,.04,-.61),
('h025',.5,4.04,171.41,1.27,.027,.28),
('h029',.06,4.08,193.64,.91,.034,.38),
('h014',.5,3.32,218.26,1.06,.025,.57),
('h006',1.18,3.91,232.73,1.26,.04,-.34),
('h032',1.03,3.93,252.02,1.2,.025,.46),
('h025',.33,3.17,260.95,1.04,.038,-.64),
('h029',.3,3.58,266.38,1.18,.033,-.46),
('h031',1.24,4.04,270.35,.87,.044,.35),
('h032',.02,3.28,274.3,.76,.031,-.44),
('h006',.01,3.75,286.04,1.05,.039,.61),
('h029',.053,3.95,289.43,.96,.021,-.41)]
for n,a,b,start,speed,level,pan in auditions:
    p=H/'takes'/(n+'.mp4')
    u=sp.check_output(ff+['-ss',str(a),'-t',str(b-a),'-i',str(p),'-vn','-ar',str(round(fs/speed)),'-ac','1','-f','f32le','-'])
    x=np.frombuffer(u,dtype='<f4')
    x=signal.sosfilt(signal.butter(3,[52,5400],fs=fs,btype='bandpass',output='sos'),x)
    t=np.arange(len(x))/fs;envelope=np.clip(np.minimum(t,t[-1]-t)/.314,0,1)
    x=level*np.tanh(.75*x/np.sqrt(np.mean(x*x)+1e-10))*envelope
    pos=pan*np.cos(np.pi*t/t[-1]);i=round(fs*start)
    mix[i:i+len(x)]+=np.stack([x*(1-pos),x*(1+pos)],axis=1)
mix.flush();del mix
sp.run(ff+['-ar',str(fs),'-ac','2','-f','f32le','-i',str(tmp),'-af','alimiter=limit=0.859:attack=4:release=80:level=0:latency=1','-c:a','pcm_s24le',str(out)],check=True)
tmp.unlink()
with out.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
(H/'evidence/ambience.json').write_text(json.dumps(dict(columns=['take','in','out','film','rate','gain','position'],cues=auditions,sha256=sha),indent=2)+'\n')

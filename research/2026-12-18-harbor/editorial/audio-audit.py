"""Check decoded stereo streams against timing, duplicate audio and clipping."""
from pathlib import Path
import hashlib,subprocess,json
import numpy as np
D=Path(__file__).resolve().parent
S=48000
results={}
meta=json.loads((D/'sound.json').read_text())
for duration in [64,300]:
    file=D/'outputs'/f'harbor-{duration}.m4a'
    with file.open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==meta['outputs'][file.stem]['sha256']
    cmd=['ffmpeg','-v','error','-threads','1','-i',str(file),'-af',f'atrim=end_sample={duration*S}','-sample_fmt','flt','-f','f32le','-']
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE)
    seen=set();levels=[];maxpeak=0.;corr=[];transients=[]
    for sec in range(duration):
        data=proc.stdout.read(S*2*4)
        x=np.frombuffer(data,dtype='<f4').reshape((S,2))
        assert np.isfinite(x).all()
        seen.add(hashlib.sha256(data).hexdigest())
        levels.append(float(20*np.log10(np.mean(x*x)**.5+1e-12)))
        maxpeak=max(maxpeak,float(np.abs(x).max()))
        corr.append(float(np.corrcoef(x.T)[0,1]))
        z=sec-(215 if duration==300 else 0)
        for t in meta['contact_seconds_64']:
            if int(t)==z:
                m=round((t-z)*S)
                if m+4000<=S:
                    transients.append({'at_seconds':round(t+sec-z,6),'first_80ms_peak_db':round(float(20*np.log10(np.max(np.abs(x[m:m+3840])))),2)})
    assert not proc.stdout.read() and proc.wait()==0
    assert len(seen)==duration and maxpeak<1 and min(levels)>-60 and len(transients)==2
    results[file.name]=dict(total_samples_per_channel=S*duration,unique_one_second_windows=len(seen),sample_peak_db=round(float(20*np.log10(maxpeak)),2),quietest_second_rms_db=round(min(levels),2),median_stereo_correlation=round(float(np.median(corr)),4),hits=transients)
(D/'audio-audit.json').write_text(json.dumps(results,indent=2)+'\n')
print(results)

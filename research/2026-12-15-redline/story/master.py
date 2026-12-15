"""Render the final three-bus mix with a scored break under the original black-box radio."""
from pathlib import Path
import subprocess as sp
import os, sys, json
import tempfile
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
here=Path(__file__).resolve().parents[1]
root=here.parents[1]
tmp=root/'.runtime/redline'
music=root/'.runtime/redline-music'
sys.path.insert(0,str(here/'audio'))
from render import mix_editorial
ff=['ffmpeg','-v','error','-y','-nostdin','-threads','2','-filter_threads','1','-filter_complex_threads','1']
def gain(t):
    expr=str(t[-1][1])
    for (x,y),(u,v) in reversed(list(zip(t,t[1:]))):
        expr=f'if(lt(t,{u}),{y}+(t-{x})*{(v-y)/(u-x):.7f},{expr})'
    return expr
score=[(0,.76),(42,.76),(46,.95),(94,.91),(139,.86),(148,.58),(155,.23),(166,.32),(173,.87),(198.9,.91),(199.95,.19),(205.7,.20),(207.4,.05),(212,.16),(218,.77),(231,.87),(252,.85),(261,.70),(273,.54),(278,.68),(288,.87),(297,.91),(299.87,0)]
with tempfile.TemporaryDirectory(dir=tmp) as folder:
    scratch=Path(folder)
    sp.run([*ff,'-i',music/'v2/redline-v2-score.wav','-i',music/'redline-low.wav',
          '-filter_complex',f"[0:a]volume='{gain(score)}':eval=frame[a];[1:a]volume=0.35,lowpass=f=160[b];[a][b]amix=inputs=2:normalize=0,afade=t=out:st=298.4:d=1.58",
          '-ar','48000','-ac','2','-c:a','pcm_s24le',scratch/'base.wav'],check=True)
    cfg=json.loads((here/'audio/timeline.json').read_text())
    cfg['mixing'].update(score_gain_db=-1.3,production_gain_db=0.0,dialogue_gain_db=0.5,score_duck_db=-6.5,production_duck_db=-5.,duck_attack_ms=44,duck_release_ms=360,master_peak_dbfs=-1.)
    stats=mix_editorial(scratch/'base.wav',scratch/'master.wav',tmp/'production.wav',tmp/'dialogue.wav',cfg,scratch)
    (here/'logs/mix.json').write_text(json.dumps(dict(settings=cfg['mixing'],measurement=stats,music=score),indent=2)+'\n')
    sp.run([*ff,'-i',scratch/'master.wav','-af','volume=2.0dB,alimiter=limit=0.803:attack=5:release=60:level=false:latency=true,afade=t=in:d=0.28,afade=t=out:st=298.85:d=1.1','-c:a','pcm_s24le',tmp/'mix.wav'],check=True)

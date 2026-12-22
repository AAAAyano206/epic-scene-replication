"""Sealed four-second conditions. Adjust only the internal guide, never the delivered image."""
from pathlib import Path
import subprocess as sp,hashlib,sys,json
import numpy as np
D=Path(__file__).resolve().parents[1]
S=D.parent/'2026-12-22-keelson'/'inputs'
specs={'g2':[(173821,0.93,0),(286469,1.07,0)],'g3':[(368839,1.,-1),(427705,1.,1)]}
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def build(stage,index,dest):
 seed,gain,phase=specs[stage][index]
 out=dest/(stage+str(index));out.mkdir(exist_ok=True,parents=True)
 path=out/'guide.mp4'
 # Camera and motion time base are not changed. Only move the brief temporal gate.
 if gain==1.:
  import shutil
  shutil.copyfile(S/'held.mp4',path)
 else:
  sp.run(['ffmpeg','-v','error','-threads','2','-y','-i',str(S/'held.mp4'),'-vf',f"lutyuv=y='clip((val-16)*{gain}+16,16,235)'",'-an','-threads','2','-c:v','libx264','-crf','12','-pix_fmt','yuv420p','-movflags','+faststart',str(path)],check=True)
 meta=dict(stage=stage,task=index,seed=seed,luma_gain=gain,contact_gate_shift_frames=phase,source=digest(S/'held.mp4'),guide=digest(path))
 (out/'task.json').write_text(json.dumps(meta,indent=2)+'\n')
def bind(task,mode,dest):
 assert mode in ['held','rear','load','damage','combined']
 meta=json.loads((task/'task.json').read_text())
 src=S/'gates.npz' if mode=='held' else D/'g1/inputs'/mode/'gates.npz'
 shift=meta['contact_gate_shift_frames']
 if shift:
  with np.load(src) as z: a={k:z[k] for k in z.files}
  orig=a['contact'].copy()
  # Blend only mask strength at window boundaries, never video frames.
  for i in range(32,60):
   alpha=min(1.,(i-31)/4,(60-i)/4)
   a['contact'][i]=np.rint((1-alpha)*orig[i]+alpha*orig[i-shift]).astype('u1')
  np.savez_compressed(dest,**a)
 else:
  import shutil
  shutil.copyfile(src,dest)
 return digest(dest)
if __name__=='__main__':
 for i in range(2):build(sys.argv[1],i,Path(sys.argv[2]))

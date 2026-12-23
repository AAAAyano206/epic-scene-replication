"""Diagnostic fork. Test two strengths of generative freedom, with an intentionally relaxed control."""
from pathlib import Path
import json,hashlib,difflib
J=Path(__file__).resolve().parents[1]
D=J.parent
source=D/'g43-motion/programs/split.py'
def main():
    s=source.read_text()
    a=s.index(' base=HOME')
    b=s.index(' control=(rows,maps,t,h,w,log,spec,original,zones)',a)
    s=s[:a]+''' # Use a real-camera street as the main visual condition. Encode the
 # learned material response independently from the street, once per GPU.
 aux=HOME/'clips'/'surface.mp4'
 file=Path((HOME/'ramdir').read_text().strip())/('surface-'+str(DEVICE)+'.npy')
 if not file.exists():
  pixels=np.fromfile(aux.with_suffix('.rgb'),dtype='u1').reshape(107,768,1344,3)
  features,_,_,_=minimax_h3_encode_reference_video_rows(stage.video_vae,pixels,stage.vae_arch_config)
  with file.open('xb') as buf:np.save(buf,features.float().cpu().numpy())
 original=torch.from_numpy(np.load(file,allow_pickle=False))
 assert original.shape==rows.shape
 emit(log,event='fields',digest=hashlib.sha256(atlas.read_bytes()).hexdigest(),
      base=hashlib.sha256(aux.read_bytes()).hexdigest(),latent=hashlib.sha256(file.read_bytes()).hexdigest())
'''+s[b:]
    s=s.replace("path=Path((HOME/'ramdir')","path=Path((HOME/'parentdir')")
    s=s.replace(' raw=ref-(target.float()+s*velocity.float())',' native=target.float()+s*velocity.float()\n raw=ref-native')
    s=s.replace(' material=ref-surface',' material=torch.zeros_like(surface)')
    a=s.index(' # Full replay outside channels')
    b=s.index(' target.copy_',a)
    s=s[:a]+''' # Plane-aware soft perimeter. Exclude both rigid bodies, pressure
 # bands, old damage and wheel locations before admitting the environment.
 world=torch.maximum(z['front'],z['protected'])
 world=world.reshape(t,h,w,2,2).permute(0,1,3,2,4).reshape(t,1,h*2,w*2)
 keep=F.max_pool2d(world,5,1,2)
 feather=F.avg_pool2d(keep,7,1,3,count_include_pad=False)
 confidence=(1.-feather).clamp(0.,1.)*(keep<.02)
 confidence=confidence.reshape(t,h,2,w,2).permute(0,1,3,2,4).reshape(-1,4)
 blend=expand(confidence*(~barrier)*(tau>=1)*(tau<=28))
 loose=spec['name'].startswith('open-')
 strength=1. if loose else .89
 g=strength*(.70+.30*(1.-stage))
 # Crossfade two predicted clean latent states. No frame is pasted into RGB.
 bg=(1.-g)*ref+g*native
 desired=clean+mix*(.75+.25*(1.-stage))
 desired=desired+blend*(bg-desired)
 support=support|(blend>0)
 if loose:
  # Stress test. Release the rigid lock except in the mechanism and use
  # the physical forecast as a sparse early prediction, including contact.
  free=(1.-expand(m)).clamp(0.,1.)
  alpha=(.13+.39*geom+.24*ident)*stage
  base=alpha*guessed+(1.-alpha)*native
  desired=desired+free*(base-desired)
  support=torch.ones_like(support)
  barrier=torch.zeros_like(barrier)
 emit(log,event='camera',step=step,free=g,pixels=int((blend>0).sum())//24)
''' +s[b:]
    out=J/'programs/photo.py'
    compile(s,str(out),'exec')
    out.write_text(s)
    (J/'programs/photo.diff').write_text(''.join(difflib.unified_diff(source.read_text().splitlines(True),s.splitlines(True),'split.py','photo.py',n=0)))
if __name__=='__main__':main()

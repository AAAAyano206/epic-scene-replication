"""Photographic stress retake. Separate phase and coarse illumination without a pasted perimeter."""
from pathlib import Path
import difflib
J=Path(__file__).resolve().parents[1]
source=J.parent/'g43-motion/programs/split.py'
def main():
    old=source.read_text()
    s=old[:old.index(' # Keep the same encoded')]+''' atlas=HOME/'clips'/'zones.npz'
 with np.load(atlas,allow_pickle=False)as data:
  zones={k:torch.from_numpy(data[k].copy())for k in data.files}
 control=(rows,maps,t,h,w,log,spec,None,zones)
 emit(log,event='fields',base=hashlib.sha256(path.read_bytes()).hexdigest(),digest=hashlib.sha256(atlas.read_bytes()).hexdigest())

'''+old[old.index('@torch.inference_mode()\ndef constrain'):old.index(' correction=(baseline')]
    s=s[:s.index(' smooth=F.avg_pool2d')]+s[s.index(' ident,touch,history,impulse='):]
    s=s.replace(' baseline=raw*(1.-ident)*(.89*stage)\n interior=(raw-.62*smooth)*ident*(.18+.53*weight)*stage\n','')
    s+="""
 # Soft spatiotemporal occupancy. The camera and all rigid bodies use one
 # denoising path. There is no second trajectory to crossfade at a boundary.
 def view(z):
  return z.view(t,h,w,24,2,2).permute(0,3,1,4,2,5).reshape(t,24,h*2,w*2)
 def pack(z):
  return z.reshape(t,24,h,2,w,2).permute(0,2,4,1,3,5).reshape(-1,96)
 def area(k):
  return zones[k].to(target.device).view(t,h,w,2,2).permute(0,1,3,2,4).reshape(t,1,h*2,w*2)
 def lift(z):
  return z.reshape(t,h,w,1).permute(0,3,1,2).repeat_interleave(2,2).repeat_interleave(2,3)
 core=torch.maximum(area('front'),area('protected')).clamp(0.,1.)
 peak=F.max_pool2d(core,5,1,2)
 field=F.avg_pool2d(peak,7,1,3,count_include_pad=False)
 field=torch.maximum(field,core)
 # Shared structure and contact condition for both arms.
 k=torch.maximum(field,lift(geom).clamp(0.,1.))
 a=(.025+.93*k)*stage
 a=torch.maximum(a,.96*lift(boost))
 metal=area('alloy').clamp(0.,1.)
 a=torch.maximum(a,(.84*stage+.14)*metal)
 # Limit the lowest spatial band of the correction in wash only.
 # Both arms preserve the generated environment rather than restoring G33.
 z=view(raw)
 coarse=F.avg_pool2d(z,9,1,4,count_include_pad=False)
 ratio=.76 if spec['name'].startswith('wash-') else .14
 correction=pack(a*(z-ratio*coarse))
 velocity.add_((correction/max(s,1.e-6)).to(velocity.dtype))
 emit(log,event='guide',step=step,sigma=s,scale=weight,schedule=stage,lock_mean=float(a.mean()),correction_rms=float(correction.square().mean().sqrt()))
 emit(log,event='camera',step=step,coarse_release=ratio,pixels=int((a>.1).sum()),metal=float(metal.sum()))
 if step==count-1:control=None
"""
    out=J/'programs/retake.py'
    compile(s,str(out),'exec');out.write_text(s)
    out.with_suffix('.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),'split.py','retake.py',n=0)))
if __name__=='__main__':main()

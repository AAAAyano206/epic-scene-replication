"""R9. Test a scale-selective change to the frozen R5 denoiser, in latent space."""
from pathlib import Path
here=Path(__file__).resolve().parent
up=here/'photo.py'
if not up.exists():up=here.parents[1]/'2026-12-25-helios/code/photo.py'
base=up.read_text()
original='return (ref.float()+(1-retain.clamp(0,1)).to(delta)*delta+room*(addition-.045*low)).to(pred)'
assert base.count(original)==1
new="""# Reduce the prior only on unoccluded surfaces. Keep wide reflection lobes.
                broad=F.avg_pool2d(delta.reshape(-1,1,*delta.shape[-2:]),13,1,6,count_include_pad=False).reshape_as(delta)
                glass_inner=glass*(1-keep)*(1-overlap)*(1-emblem)*(1-slot)
                zone=(room+.52*glass_inner.to(delta)+.40*rubber.to(delta)*(1-parts.to(delta)))
                gain=(.08,.12,.18,.25,.32,.38,.37,.29)[step]
                extra=gain*zone.clamp(0,1)*(delta-.78*broad)
                return (ref.float()+(1-retain.clamp(0,1)).to(delta)*delta+room*(addition-.045*low)+extra).to(pred)"""
new=new.replace('glass_inner=','overlap=torch.maximum(raised,torch.maximum(parts,rim))\n                glass_inner=')
base=base.replace(original,new).replace("'optics'","'exposure'")
exec(compile(base,str(up),'exec'))

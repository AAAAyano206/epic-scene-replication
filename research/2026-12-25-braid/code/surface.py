"""One intervention on the optics sampler. Route local residuals by projected material."""
from pathlib import Path
source=Path(__file__).with_name('photo.py')
program=source.read_text()
anchor='return (ref.float()+(1-retain.clamp(0,1)).to(delta)*delta+room*(addition-.045*low)).to(pred)'
# Expose more of the model's fine bands. Tether the low band and all identifiers.
extra="""base_estimate=ref.float()+(1-retain.clamp(0,1)).to(delta)*delta+room*(addition-.045*low)
                y=delta.reshape(-1,1,*delta.shape[-2:])
                local=F.avg_pool2d(y,3,1,1,count_include_pad=False).reshape_as(delta)
                broad=F.avg_pool2d(y,9,1,4,count_include_pad=False).reshape_as(delta)
                # anchors include seam, seat insert, steering, mirror, lamp, lettering, hub and caliper
                anchor=torch.maximum(torch.maximum(parts,emblem),torch.maximum(torch.maximum(rim,mirror),seat)).clamp(0,1)
                allowable=torch.maximum(tyre*.89,torch.maximum(glass*.48,paint*.92))
                support=(obj*allowable*(1-anchor)*(1-slot)).clamp(0,1).to(delta)
                residual=.69*(delta-local)+.36*(local-broad)
                fraction=(.12,.28,.53,.70,.79,.84,.91,.91)[step]
                return (base_estimate+fraction*support*.78*torch.tanh(residual/.78)).to(pred)"""
assert program.count(anchor)==1
program=program.replace(anchor,extra)
program=program.replace("tyre=grid(band(mask(ma==7),9))","tyre=grid(band(mask(ma==7),9))\n    seat=grid(band(spread(mask(np.isin(ma,[37,38])),11),9))")
program=program.replace("meta=dict(view=i,", "meta=dict(sampler='surface.py',view=i,")
exec(compile(program,str(source),'exec'))

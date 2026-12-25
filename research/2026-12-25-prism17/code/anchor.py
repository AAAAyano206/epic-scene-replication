"""Limit the model's coarse repaint to a small part of its proposal on free paint."""
from pathlib import Path
path=Path(__file__).with_name('release.py')
src=path.read_text()
a='                return (base_estimate+fraction*n_room*det+extra).to(pred)'
b="""                # Use the shared physical environment as the low-frequency anchor.
                guess=base_estimate+fraction*n_room*det
                drift=guess-ref.float()
                smooth=F.avg_pool2d(drift.reshape(-1,1,*drift.shape[-2:]),9,1,4,count_include_pad=False).reshape_as(delta)
                fixed=ref.float()+.23*smooth+.31*torch.tanh((drift-smooth)*2.2)
                return (guess+body_room*(fixed-guess)+.36*soft*trim*strength2*torch.tanh(micro*1.10)).to(pred)"""
assert src.count(a)==1
src=src.replace(a,b).replace("sampler='release-"+'"+recipe+"'+"'", "sampler='anchor.py'")
assert "sampler='anchor.py'" in src
exec(compile(src,str(path),'exec'))

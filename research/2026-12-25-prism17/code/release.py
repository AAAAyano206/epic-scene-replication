"""Contrast a less restrictive surface prior against the same protected assembly.
Run with JOB INPUT VIEW rubber SEED. This changes only the denoiser response.
"""
from pathlib import Path
import os
recipe=os.environ.get("SURFACE_PASS","free")
assert recipe in ("free","guided")
source=Path(__file__).with_name("neural.py")
program=source.read_text()
old='    return program\n'
patch="""    inside='''
                metal=grid(band(spread(mask(np.isin(ma,[4,5,6,13,14,15,21,31,32,33,34,35,36,39,40])),5),9))
                hard=torch.maximum(torch.maximum(anchor,metal),torch.maximum(keep,slot)).clamp(0,1)
                body_room=(paint*(1-hard)*(1-over)).clamp(0,1).to(delta)
                mid=F.avg_pool2d(yy,13,1,6,count_include_pad=False).reshape_as(delta)
                micro=delta-mid
                strength2=(.25,.35,.48,.60,.73,.79,.82,.84)[step]
                soft=((1-hard).clamp(0,1)*obj).to(delta)
                trim=torch.maximum(tyre,torch.maximum(.67*disc,.84*leather)).to(delta)
                surface=(body_room + soft*trim).clamp(0,1).to(delta)
                extra=surface*(strength2*TO_CHANGE)
                return (base_estimate+fraction*n_room*det+extra).to(pred)'''
    inside=inside.replace("TO_CHANGE",DETAIL_EXPR)
    program=_once(program,"                return (base_estimate+fraction*n_room*det).to(pred)",inside)
    return _once(program,"sampler='neural.py'",SAMPLER)
"""
expr={'free':'.53*torch.tanh(micro*1.35)+.22*mid','guided':'.22*torch.tanh(micro*1.35)-.09*mid'}[recipe]
assert program.count(old)==1
program=program.replace(old,patch.replace("DETAIL_EXPR",repr(expr)).replace("SAMPLER",repr("sampler='release-"+recipe+"'")))
exec(compile(program,str(source),'exec'))

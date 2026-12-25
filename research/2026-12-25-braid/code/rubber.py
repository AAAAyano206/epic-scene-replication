"""Narrow the material support. Keep the exact same stamp lock active in the control."""
from pathlib import Path
import sys
source=Path(__file__).with_name('surface.py')
program=source.read_text()
def once(a,b):
    global program
    assert program.count(a)==1,a
    program=program.replace(a,b)
# Change only the additional model support, not the input geometry.
strength={'stamp':0,'rubber':1}[sys.argv[4]]
once('allowable=torch.maximum(tyre*.89,torch.maximum(glass*.48,paint*.92))',f'allowable=tyre*.89*{strength}')
once('base_estimate=ref.float()', '''marks=grid(band(spread(mask(np.isin(ma,[39,40])),7),9)).to(retain)
                retain=torch.maximum(retain,.998*marks)
                base_estimate=ref.float()''')
once('anchor=torch.maximum(torch.maximum(parts,emblem)','anchor=torch.maximum(torch.maximum(torch.maximum(parts,marks),emblem)')
once("meta=dict(sampler='surface.py',view=i,",f"meta=dict(sampler='rubber.py',extra_tyre={strength},view=i,")
sys.argv[4]='optics'
exec(compile(program,str(source),'exec'))

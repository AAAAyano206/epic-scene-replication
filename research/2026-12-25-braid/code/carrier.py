"""Protect the connected assembly, including grille contact, not the bright glyphs alone."""
from pathlib import Path
f=Path(__file__).with_name('rubber.py')
code=f.read_text()
before='marks=grid(band(spread(mask(np.isin(ma,[39,40])),7),9)).to(retain)'
after='''rubber_marks=grid(band(spread(mask(ma==39),7),9))
                rear_body=grid(band(spread(mask(np.isin(ma,[31,32,33,34,35,36,40])),47),17))
                marks=torch.maximum(rubber_marks,rear_body).to(retain)'''
assert code.count(before)==1
exec(compile(code.replace(before,after).replace("sampler='rubber.py'","sampler='carrier.py'"),str(f),'exec'))

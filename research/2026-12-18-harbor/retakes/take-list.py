"""Resolve only checked first frames. A rendered frame has priority over text."""
from pathlib import Path
import shutil
D=Path(__file__).resolve().parent
shots={75:'r005',76:'h076',77:'h077',81:'h081',82:'h082',83:'h003',84:'h084',85:'r006',86:'r007',87:'r001',90:'h090',91:'h091',92:'h092',4:'h004',5:'r004',8:'r006',3:'h003',2:'h078'}
for i,still in shots.items():
    key=f'h{i:03}'
    src=D.parent/'editorial/prompts'
    args=(src/(key+'.args')).read_text().split()
    (D/(key+'.args')).write_text(' '.join(args[:3]+[still])+'\n')
    shutil.copyfile(src/(key+'.txt'),D/(key+'.txt'))

"""Out-of-fold confidence data. No evaluation camera is used at any stage."""
import fuse,numpy as np,sys
from pathlib import Path
usable=np.load('cache/pts.npz')['train']
fuse.TEST=list(map(int,usable[2::4]))
assert len(fuse.TEST)==28
fuse.BAD=fuse.BAD+[1,40,34,74,24,14]
fuse.fuse(Path('car'),Path('masks'),Path('fold'))

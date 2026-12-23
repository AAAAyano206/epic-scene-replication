"""Make a single-variable A/B test from free/programs/picture.py."""
import numpy as np,shutil,sys
from pathlib import Path
D=Path(__file__).resolve().parents[1]
src=Path(sys.argv[1]) if len(sys.argv)>1 else D/'free'
for n,scale in [('passive',1.),('bound',.35)]:
    for ext in ['.npz','.attn.npz','.material.npz','-end.png']:
        target=D/'evidence'/(n+ext)
        shutil.copyfile(src/'evidence'/('passive'+ext),target)
        if ext=='.material.npz' and scale!=1.:
            state=dict(np.load(target));door=state['part']==3
            assert door.sum()==180
            state['gain'][door]*=scale
            np.savez_compressed(target,**state)
    shutil.copyfile(src/'outputs/passive-guide.mp4',D/'outputs'/(n+'-guide.mp4'))

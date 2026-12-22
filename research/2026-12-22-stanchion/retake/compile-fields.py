"""Project the same part binding onto H3's unpatched spatial lattice."""
import numpy as np
from pathlib import Path
import shutil
root=Path(__file__).resolve().parent
ev=root/'evidence'
src=root.parent/'first'
shutil.copyfile(src/'operator.py',root/'operator.py')
state=src/'evidence/both.attn.npz'
z=np.load(state,allow_pickle=False)
def field(i,dy,dx):
    row=z['rows'][i]
    t,y,x=row//1008,row//42%24,row%42
    j,k=2*y+dy,2*x+dx
    door=z['part'][i]==3
    u,v=z['uv'][i]
    w=z['weight'][i]
    r=z['peer'][i]
    if door:
        # Bilinear anchor backprojection. Fractional offset is shared by
        # four corners of the same body patch. Never recurse on a new crease.
        sy=j+2*(w@(r//42%24)-y)
        sx=k+2*(w@(r%42)-x)
        strength=.85*z['gain'][i]
    else:
        # The road edge cannot travel down. Inverse-sample the moving
        # shoulder above it. Use an explicit depth proxy at this view.
        factor=np.clip(1.04-v-(dy-.5)*.28,0,1)
        sy=j-min(1.,z['mm'][i]*.092/16)*factor
        sx=k
        strength=(.55+.35*z['force'][i])*z['gain'][i]
    a,b=np.floor([sy,sx]).astype(int)
    assert 0<=a<47 and 0<=b<83
    src=z['source'][i]*4032+a*84+b
    Y,X=sy-a,sx-b
    return dict(dst=t*4032+j*84+k,donor=src+np.array([0,1,84,85]),weight=[(1-Y)*(1-X),(1-Y)*X,Y*(1-X),Y*X],
                part=z['part'][i],vertex=z['vertex'][i],gain=strength,stamp=z['stamp'][i])
for n in ['repeat','memory','strain','coupled']:
    shutil.copyfile(state,ev/(n+'.attn.npz'))
    if n=='repeat':continue
    cells=[field(i,dy,dx) for i,p in enumerate(z['part']) if n=='coupled' or (p==3)==(n=='memory')
           for dy in range(2) for dx in range(2)]
    arrays={k:np.asarray([c[k] for c in cells],dtype='f4' if k in ('weight','gain') else 'i8') for k in cells[0]}
    assert len(set(arrays['dst']))==len(cells) and np.allclose(arrays['weight'].sum(1),1)
    assert (arrays['donor']//4032<=(arrays['dst']//4032)[:,None]).all()
    np.savez_compressed(ev/(n+'.material.npz'),**arrays)
    print(n,len(cells))

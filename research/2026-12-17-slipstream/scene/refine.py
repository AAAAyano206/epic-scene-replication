"""Conforming longest-edge bisection before skinning long panels to the crash cage."""
import numpy as np

def refine(v,ix=None,edge=.055):
    v=v if ix is None else v[ix]
    q=v.reshape(-1,3,10)
    blocks=[]
    for _ in range(34):
        u=q[:,:,:3]
        lens=np.sum((u-np.roll(u,-1,axis=1))**2,axis=2)
        # Painted edges are subdivided identically on shared triangles.
        upper=q[:,:,9]<=1.1
        top=upper|np.roll(upper,-1,axis=1)
        score=lens/np.where(top,edge**2,.122**2)
        k=score.argmax(1)
        more=score.max(1)>1.
        blocks.append(q[~more])
        if not more.any():break
        ix=(k[more,None]+np.arange(3)[None])%3
        a,b,c=q[np.flatnonzero(more)[:,None],ix].transpose(1,0,2)
        m=(a+b)*.5
        norm=np.linalg.norm(m[:,3:6],axis=1,keepdims=True)
        m[:,3:6]=np.where(norm>1.e-4,m[:,3:6]/np.maximum(1.e-4,norm),a[:,3:6])
        m[:,9]=a[:,9]
        q=np.concatenate([np.stack([a,m,c],axis=1),np.stack([m,b,c],axis=1)])
    else:raise AssertionError('non-converging edge bisection')
    out=np.concatenate(blocks).reshape(-1,10)
    assert np.all(np.isfinite(out))
    return np.ascontiguousarray(out,'f')

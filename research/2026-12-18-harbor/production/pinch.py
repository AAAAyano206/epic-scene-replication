"""Compute clearance between the blue cable and the moving, displaced hubs."""
import numpy as np
from guide import rotate
def centers(idx,tick):
    offsets=np.array([[x,y,.34736] for x in [-.74886,.74886] for y in [1.51953,-1.39591]])
    if tick>[6784,7069][idx-11]:
        offsets[int(idx==11),0]+=[.159023,.18][idx-11]
    return offsets
def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)
def bend(xyz,rows):
    old=xyz.copy()
    xyz=xyz.copy()
    for i in (11,12):
        car=rows[i]
        if np.linalg.norm(xyz[-1]-car[:3])>10:continue
        m=rotate(car)
        if m[2,2]<.68:continue
        local=(xyz-car[:3])@m
        q=np.vstack([centers(i,0),centers(i,8000)[:2]])
        # Distribute load over a wider contact patch than the raw tyre profile.
        for c in q:
            delta=local-c
            near=smooth((.82-np.abs(delta[:,0]))/.37)*smooth((.98-np.abs(delta[:,1]))/.39)
            near*=smooth((delta[:,2]+.60)/.23)
            near[[0,-1]]=0
            xyz[:,2]-=np.maximum(xyz[:,2]-.041,0)*near
    # The shortest vertical route at fixed plan points is the lower convex hull.
    if np.min(xyz[:,2]-old[:,2])<-.00001:
        dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xyz[:,:2],axis=0),axis=1))]
        edges=[]
        def grad(a,b):return (xyz[b,2]-xyz[a,2])/max(.00001,dist[b]-dist[a])
        for i in range(len(xyz)):
            while len(edges)>1 and grad(edges[-2],edges[-1])>grad(edges[-1],i):edges.pop()
            edges.append(i)
        xyz[:,2]=np.interp(dist,dist[edges],xyz[edges,2])
    return xyz
def push(nodes,car,c):
    m=rotate(car)
    if m[2,2]<.68:return 0.
    t=np.arange(64)[None,:,None]/64
    u=(nodes[:-1,None,:]*(1-t)+nodes[1:,None,:]*t).reshape(-1,3)
    a=(u-car[:3])@m-c
    valid=(np.abs(a[:,0])<.151)&(np.abs(a[:,1])<.388)
    if not np.any(valid):return 0.
    q=a[valid]
    needed=q[:,2]+np.sqrt(np.maximum(.388**2-q[:,1]**2,0))
    return max(float(np.max(needed)),0.)

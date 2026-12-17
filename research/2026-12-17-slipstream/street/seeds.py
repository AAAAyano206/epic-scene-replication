"""Reject the road traffic and the distant background. Fuse observations into voxel seeds."""
from pathlib import Path
import numpy as np,cv2 as cv,sys,json
root=Path(__file__).resolve().parent
cv.setNumThreads(1)
def select(r,scene):
    src=r/('survey'+scene)
    f=np.load(src/'source.npz')
    a=f['samples']
    intr=f['K'];view=f['views'];test=f['hold']
    # The component is a surveyed building, with recesses, an arch and window returns.
    x0,slope,y0,y1,z0,z1,interval={'019':(22.43,.049,19.,97.,.65,14.0,.085),'024':(13.09,.038,2.,111.,.75,9.2,.075)}[scene]
    coords=(x0,slope,y0,y1,z0,z1)
    region=(np.abs(a[:,0]-x0-slope*a[:,1])<2.3)&(a[:,1]>=y0)&(a[:,1]<y1)&(a[:,2]>=z0)&(a[:,2]<z1)
    a=a[region]
    # Robust depth per facade cell, seeded only by non-test stereo pairs.
    cells=np.floor((a[:,1:3]-[y0,z0])/interval).astype('i')
    key=cells[:,0]*2048+cells[:,1]
    order=np.lexsort((a[:,0],key));ids,first,count=np.unique(key[order],return_index=True,return_counts=True)
    c=a[order[first+count//2]]
    n,m=[int(np.ceil(v/interval)) for v in (z1-z0,y1-y0)]
    ij=np.array(np.divmod(ids,2048)).T[:,::-1]
    d=np.zeros((n,m,4),'f')
    d[tuple(ij.T)]=np.column_stack((c[:,0]-x0-c[:,1]*slope,c[:,3:6]))
    denom=np.full((n,m),'0',dtype='f')
    denom[tuple(ij.T)]=1.
    for sigma in [1.,3.,11.,33.]:
        mask=denom==0
        if not mask.any():break
        support=cv.GaussianBlur(denom,(0,0),sigma)
        vals=cv.GaussianBlur(d,(0,0),sigma)/np.maximum(support[:,:,None],1.e-7)
        take=mask&(support>.002)
        d[take]=vals[take];denom[take]=1.
    thick=cv.medianBlur(d[:,:,0],5)
    z,y=np.indices((n,m),dtype='f');y=y0+(y+.5)*interval;z=z0+(z+.5)*interval
    xyz=np.stack([x0+y*slope+.82*thick,y,z],2)
    pool=np.dstack((xyz,d[:,:,1:])).reshape(-1,6)
    out=r/scene;out.mkdir(exist_ok=True)
    names=[];ct=[];H,W=432,768
    j,i=np.indices((H,W),dtype=np.float32);grid=np.stack([i,j,np.ones_like(j)],2)
    for k in range(len(view)):
        R=view[k,:3,:3].T;p=-R@view[k,:3,3];rays=grid@(R @ np.linalg.inv(intr[k])).T
        depth=(x0+slope*p[1]-p[0])/np.maximum(.01,rays[:,:,0]-slope*rays[:,:,1])
        pp=p+depth[:,:,None]*rays
        mask=(pp[:,:,1]>y0+.6)&(pp[:,:,1]<y1-.6)&(pp[:,:,2]>z0+.2)&(pp[:,:,2]<z1-.2)&(depth<65)&(depth>7)
        if mask.sum()<16000:continue
        im=cv.imread(str(src/f'{k:03}.png'))
        # Only the elevated static part of the facade is used. No road-level faces or plates in the published comparison.
        a2=mask&(pp[:,:,2]>2.6)
        im[~mask]=0
        cv.imwrite(str(out/f'{len(names):03}.jpg'),im,[1,97])
        cv.imwrite(str(out/f'{len(names):03}.png'),(mask.astype('u1')+a2.astype('u1')))
        names.append(k);ct.append(int(mask.sum()))
    info=dict(scene=scene,calibration=coords,photos=names,heldout=[i for i in names if test[i]],train=[i for i in names if not test[i]],seeds=len(pool),triangulated=len(f['samples']),building_observations=len(a),step_m=interval)
    (root/f'{scene}-capture.json').write_text(json.dumps(info,indent=2)+'\n')
    np.savez_compressed(out/'pool.npz',samples=pool.astype('f'),K=intr[names],view=view[names],hold=test[names],spacing=interval,box=coords)
    print(scene,len(pool),len(names),sum(test[names]),len(a))
if __name__=='__main__':
    for s in sys.argv[2:]:select(Path(sys.argv[1]),s)

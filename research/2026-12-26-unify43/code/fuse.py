"""Fuse RGB-D samples in the physical car frame. Keep cameras out for testing."""
import cv2 as cv, numpy as np, json,time,sys
from pathlib import Path
TEST=[1,40,34,74,24,14]
BAD=[12,13,15,27,28,33,75,63,71,78,90,102,103,118,124]
AXES=np.array([[.9615205,.0033704,.27471253],[-.00546595,.99996151,.00686303],[-.27467883,-.00810051,.96150191]],'f')
ORIGIN=np.array([.10010123,-.39010137,.15853648],'f')
def fuse(path,md,out):
    t=time.time();d=np.load(path/'scan.npz');K=d['K'];pose=d['pose'];z=d['z'].astype('f')*.001
    W=np.eye(4,dtype='f');W[:3,:3]=AXES;W[:3,3]=-AXES@ORIGIN
    pose=W@pose;K[:,:2]*=2/3
    xyz=[];color=[];radi=[];views=[];density=[]
    y,x=np.mgrid[:192,:256];q=np.stack([x+.5,y+.5,np.ones_like(x)],-1).astype('f')
    out.mkdir(parents=True,exist_ok=True)
    for i,(k,P) in enumerate(zip(K,pose)):
        if i in BAD:continue
        im=cv.imread(str(path/f'{i:03}.jpg'))
        m=cv.imread(str(md/f'{i:03}.png'),0)
        m=cv.morphologyEx(m,cv.MORPH_OPEN,np.ones((3,3),np.uint8))
        _,labels,stats,_=cv.connectedComponentsWithStats(m)
        m=np.uint8(labels==1+stats[1:,4].argmax())*255
        m=cv.morphologyEx(m,cv.MORPH_CLOSE,np.ones((5,5),np.uint8))
        im=cv.resize(im,(640,480),interpolation=cv.INTER_AREA)
        a=cv.resize(m,(640,480),interpolation=cv.INTER_AREA)
        cv.imwrite(str(out/f'{i:03}.png'),np.dstack([im,a]))
        if i in TEST:continue
        small=k.copy();small[:2]*=.4
        world=((q@np.linalg.inv(small).T)*z[i,:,:,None])@P[:3,:3].T+P[:3,3]
        s,h,f=world.transpose(2,0,1)
        ok=(cv.resize(m,(256,192),interpolation=cv.INTER_AREA)>230)&(abs(s)<1.14)&(h>-.05)&(h<1.65)&(abs(f)<2.55)&(z[i]>.45)
        ok &= (abs(z[i]-cv.medianBlur(z[i],5))<.075)
        ok &= (h>.115)|((abs(s)>.57)&(abs(abs(f)-1.38)<.38))
        xyz.append(world[ok]);color.append(cv.resize(im,(256,192),interpolation=cv.INTER_AREA)[ok,::-1])
        radi.append(z[i][ok]/small[0,0]);views.append(i);density.append(int(ok.sum()))
    xyz=np.concatenate(xyz);color=np.concatenate(color);radi=np.concatenate(radi)
    # Randomise views before voxel sampling. Preserve source index and the untouched test split.
    rng=np.random.default_rng(430);seq=rng.permutation(len(xyz))
    cells=np.floor((xyz[seq]+4)*150.).astype('int64')
    _,idx=np.unique(cells@np.array([4000000,2000,1]),return_index=True)
    ix=seq[idx]
    np.savez_compressed(out/'pts.npz',xyz=xyz[ix],color=color[ix],radius=radi[ix],K=K,pose=pose,train=views,test=TEST,idx=d['idx'])
    stats=dict(seed=430,test=TEST,excluded=BAD,train=views,capture_ids=d['idx'].tolist(),samples=len(xyz),voxels=len(idx),n=density,
               percentiles=np.percentile(xyz,[.5,5,50,95,99.5],0).tolist(),seconds=round(time.time()-t,3))
    (out/'points.json').write_text(json.dumps(stats,indent=1)+'\n')
    print(len(views),len(xyz),len(ix),np.round(stats['percentiles'],2))
if __name__=='__main__':fuse(*map(Path,sys.argv[1:4]))

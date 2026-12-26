"""Move only training RGBs, poses and training stereo seeds to the fitter."""
import hashlib,json,sys
from pathlib import Path
import cv2 as cv
import numpy as np
def export(input_file,pairs,base):
    base.mkdir(exist_ok=True,parents=True)
    d=np.load(input_file,allow_pickle=False)
    T,K,ids,test=(d[k] for k in ('T','K','ids','test'))
    train=np.setdiff1d(np.arange(len(ids)),test)
    assert not set(train)&set(test)
    left=sorted(pairs.glob('*left.jpg'))
    points=[];pixels=[];scales=[];frames=[];images={}
    (base/'train').mkdir(exist_ok=True)
    (base/'test').mkdir(exist_ok=True)
    rgba=d['rgb'];ds=d['depth']
    for i,j in enumerate(ids):
        im=rgba[i];path=left[j]
        assert np.array_equal(cv.imread(str(path))[:,:,::-1],im)
        images[str(j)]=hashlib.sha256(path.read_bytes()).hexdigest()
        if i in test:
            cv.imwrite(str(base/'test'/f'{i:02}.png'),im[:,:,::-1]);continue
        (base/'train'/f'{i:02}.jpg').write_bytes(path.read_bytes())
        z=ds[i].astype('f');step=4
        Y,X=np.mgrid[(i*3)%step:z.shape[0]:step,(i*5+1)%step:z.shape[1]:step]
        a=z[Y,X]
        ok=(a>.9)&(a<85)&(abs(cv.medianBlur(z,5)[Y,X]-a)<np.maximum(.11,.065*a))
        x,y,dist=X[ok],Y[ok],a[ok]
        camera=np.stack([(x-K[0,2])/K[0,0],(y-K[1,2])/K[1,1],np.ones_like(x)],1)*dist[:,None]
        world=(camera-T[i,:3,3])@T[i,:3,:3]
        points.append(world.astype('f'));pixels.append(im[y,x]);scales.append((dist*step/K[0,0]).astype('f'))
        frames.append(np.full(len(x),i,dtype='i2'))
    assert not set(np.concatenate(frames))&set(test)
    np.savez_compressed(base/'scene.npz',T=T.astype('f'),K=K.astype('f'),ids=ids,train=train,test=test,xyz=np.vstack(points),color=np.vstack(pixels),scale=np.concatenate(scales),frame=np.concatenate(frames))
    report=json.loads(d['diagnostics_json'].item());report.update(train=train.tolist(),test=test.tolist(),indices=ids.tolist(),left_hash=images,seed_points=sum(map(len,points)))
    print(report['summary'],report['seed_points'])
    (base/'poses.json').write_text(json.dumps(report,indent=1)+'\n')
if __name__=='__main__':export(*map(Path,sys.argv[1:4]))

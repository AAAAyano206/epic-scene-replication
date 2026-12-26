"""Select matched camera / RGB-D captures. Storage is private and relative."""
import cv2 as cv, numpy as np,json,sys,hashlib
from pathlib import Path

def load(p):
    data=json.loads(p.read_text())
    K=np.array(data['intrinsics'],float).reshape(3,3)
    # ARKit looks along -Z, camera +Y points up.
    c2w=np.array(data['cameraPoseARFrame'],float).reshape(4,4)@np.diag([1,-1,-1,1])
    return K,c2w

def main(car,out):
    out.mkdir(parents=True,exist_ok=True); paths=sorted(car.glob('frame_*.jpg'))
    intr=[];poses=[];idx=[];depth=[];hashes=[]
    for i,f in enumerate(paths):
        k,c=load(f.with_suffix('.json'))
        im=cv.imread(str(f),cv.IMREAD_REDUCED_COLOR_2)
        assert im.shape==(720,960,3),im.shape
        k[:2]*=.5
        dp=car/f.name.replace('frame_','depth_').replace('.jpg','.png')
        z=cv.imread(str(dp),-1)
        assert z.shape==(192,256)
        idx.append(int(f.stem.split('_')[-1]));intr.append(k);poses.append(c);depth.append(z)
        cv.imwrite(str(out/f'{i:03}.jpg'),im,[cv.IMWRITE_JPEG_QUALITY,96])
        hashes.append(dict(frame=idx[-1],image=hashlib.sha256(f.read_bytes()).hexdigest(),
                           depth=hashlib.sha256(dp.read_bytes()).hexdigest(),
                           camera=hashlib.sha256(f.with_suffix('.json').read_bytes()).hexdigest()))
    np.savez_compressed(out/'scan.npz',K=np.array(intr,'f'),pose=np.array(poses,'f'),z=depth,idx=idx)
    (out/'capture.json').write_text(json.dumps({'id':car.name,'count':len(paths),'sha256':hashes},indent=1)+'\n')
    print(car.name,len(paths),'views')
if __name__=='__main__': main(*map(Path,sys.argv[1:3]))

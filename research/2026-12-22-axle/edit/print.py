"""A shot-wide photographic transfer and soft ground contact from projected 3D geometry."""
from pathlib import Path
import cv2 as cv,numpy as np,subprocess as sp,json,sys
from measure import d,s,movies
cv.setNumThreads(1)
P=movies()
def palette(file):
    c=cv.VideoCapture(str(file))
    sample=np.vstack([c.read()[1][::16,::16].copy() for _ in range(96)])
    c.release()
    return np.percentile(sample,[1,5,20,50,80,95,99],axis=(0,1))
def transfer(a,b):
    x=np.arange(256);lut=[]
    for channel in range(3):
        y=np.interp(x,[0,*a[:,channel],255],[0,*b[:,channel],255])
        lut.append(x+.52*np.clip(y-x,-19,19))
    return np.asarray(lut).T.astype('f')
if __name__=='__main__':
    src=P[sys.argv[1]];dest=d/'outputs'/(sys.argv[2]+'.mp4')
    a,b=palette(src),palette(P['c3'])
    lut=transfer(a,b)
    source=cv.VideoCapture(str(src))
    ids=np.load(s/'ids.npz')['ids']
    support=np.load(d/'inputs/support.npz')['projection']
    enc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-an','-c:v','libx264','-threads','2','-crf','13','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],stdin=sp.PIPE)
    for n in range(96):
        ok,image=source.read();assert ok
        rgb=cv.LUT(image,lut.reshape(1,256,3))
        road=(ids[(5*n+2)//4]==5).astype('f')
        shade=cv.resize(support[n],(1344,624)).astype('f')/255
        weight=cv.GaussianBlur(road*shade,(0,0),3.)
        # Protect bright scrape glints and avoid changing the actual car's contour.
        exposure=1-.49*weight*np.clip((207.-np.max(rgb,axis=2))/107.,0.,1.)
        rgb*=exposure[:,:,None]
        enc.stdin.write(np.clip(rgb+.5,0,255).astype('uint8').tobytes())
    enc.stdin.close();assert enc.wait()==0
    (d/'evidence'/(dest.stem+'-grade.json')).write_text(json.dumps(dict(source=src.stem,ref='c3',percentiles=[1,5,20,50,80,95,99],input_bgr=a.tolist(),target_bgr=b.tolist(),strength=.52,shadow_max=.49),indent=2)+'\n')

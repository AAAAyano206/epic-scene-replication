"""Read the A in the centre of the rim in rectified polar coordinates.
Steering, lens and axle position define the plane, never its rolling angle."""
import sys,json
from pathlib import Path
import cv2 as cv
import numpy as np
import camera,take,motion
P=Path(__file__).resolve().parent;O=P/'outputs'
angles=np.linspace(0,2*np.pi,720,endpoint=False)
radius=np.linspace(.004,.019,19)[:,None]
points=np.stack((radius*np.sin(angles),np.full((19,720),-.126),radius*np.cos(angles)),axis=2)
def read(image,t):
    state=motion.at(t);q=state['red'];cam=np.asarray(camera.camera(t,state,camera.shotid(t)))
    axle=np.array([q['x'],q['y'],.344])+take.R(z=q['yaw'])@[1.325,-.827,0]
    face=points@take.R(z=q['yaw']+q['wheels']['FR']['steer']).T+axle-cam[0,:3]
    X=face@cam[1,:3];Y=face@cam[2,:3];Z=face@cam[3,:3]
    h,w=image.shape[:2]
    at=np.stack([w/2-.5+w*.5*X/(cam[0,3]*Z),h/2-.5-w*.5*Y/(cam[0,3]*Z)],axis=-1)
    signal=cv.remap(image,at.astype('f'),None,cv.INTER_LINEAR)[:,:,2].astype('f')
    signal-=signal.mean(axis=1,keepdims=True)
    return np.fft.rfft(signal/np.maximum(signal.std(axis=1,keepdims=True),3),axis=1)
def check(name,n,stride):
    cap=cv.VideoCapture(str(O/(name+'.mp4'))) if name!='frames' else None
    patterns=[];truth=[]
    for i in range(n):
        f=4608+i*stride;t=f/96
        im=cap.read()[1] if cap else cv.imread(str(O/'frames'/('%05d.ppm'%f)))
        if im is None:break
        a=read(im,t)
        patterns.append(a)
        truth.append(motion.at(t)['red']['wheels']['FR']['spin'])
    if cap:cap.release()
    # Align a median template across different light pools. Find the strongest
    # match through 360 degrees with no motion prior or directional constraint.
    patterns=np.asarray(patterns)
    base=patterns[0]
    images=np.fft.irfft(patterns)
    for it in range(3):
        corr=np.fft.irfft((patterns*np.conj(base)).sum(1))
        step=corr.argmax(axis=1)
        base=np.fft.rfft(np.median(np.array([np.roll(v,-k,axis=1) for v,k in zip(images,step)]),axis=0))
    measured=step*(np.pi*2/720)
    m=np.unwrap(measured);m-=m[0];diff=np.degrees(np.diff(m))
    err=np.degrees(m-truth+truth[0])
    result=dict(frames=len(m),turns=float((m[-1]-m[0])/(2*np.pi)),expected_turns=(truth[-1]-truth[0])/(2*np.pi),p95_angle_error_deg=float(np.percentile(abs(err),95)),max_angle_error_deg=float(max(abs(err))),reverse_or_stationary=int(sum(diff<=0)),min_step_deg=float(diff.min()),max_step_deg=float(diff.max()))
    print(name,result)
    return result
if __name__=='__main__':
    if len(sys.argv)>1:check('frames',int(sys.argv[1]),1)
    else:
        res={k:check(k,204//stride,stride) for k,stride in [('quarter',1),('turn',2)]}
        (P/'logs/hub.json').write_text(json.dumps(res,indent=2)+'\n')


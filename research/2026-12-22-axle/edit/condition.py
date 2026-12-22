"""Register 30Hz Cosmos appearance and projected 120Hz mechanical parts to the H3 input."""
from pathlib import Path
import cv2 as cv,numpy as np,sys,subprocess as sp
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
s=d/'structure';o=d/'inputs'
updated=__name__=='__main__' and len(sys.argv)>2 and sys.argv[2]=='finish'
if updated:s=s/'contact'
ids=np.load(s/'ids.npz')['ids']
parts=np.load(s/'parts.npz')['parts']
W,H=1344,624
def source(p):
    cap=cv.VideoCapture(str(p))
    assert cap.isOpened(),p
    def at(n):
        while cap.get(cv.CAP_PROP_POS_FRAMES)<=n:
            ok,im=cap.read()
            assert ok
        return cv.resize(im,(W,H),interpolation=cv.INTER_LANCZOS4)
    return at
def writer(path):
    return sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-an','-pix_fmt','yuv420p','-c:v','libx264','-crf','13','-threads','2','-preset','fast','-movflags','+faststart',str(path)],stdin=sp.PIPE)
def soft(a,sigma):return cv.GaussianBlur(a.astype('f'),(0,0),sigma)
def dil(a,r):return cv.dilate(a.astype('uint8'),cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*r+1,2*r+1)))
def build(label='detail',name='mechanical'):
    cosmos=source(d/'outputs'/(label+'.mp4'));physical=source(s/'base-120.mp4')
    a=writer(o/(label+'-clean.mp4'));b=writer(o/(name+'.mp4'))
    fields=[];regions=[]
    for i in range(96):
        j=(i*5+2)//4
        rgb=cosmos(j);base=physical(i*5);m=ids[j];p=parts[j]
        # The latent video guide is disposable. The decoder does not see these as final pixels.
        a.stdin.write(rgb.tobytes())
        vehicle=((m>=1)&(m<=4)); solid=(m==8)|(m==9)
        mech=(p>0)&(p<=3)
        # Keep the four wheels, their sockets, exhaust and underbody from the same physical car.
        # Preserve coloured bodywork on tow trucks, median shape, floor and cable contact.
        field=np.maximum.reduce([vehicle*.74,((m==1)|(m==2))*.96,(m==3)*.38,solid*.98,dil(mech,5)*1.,(p==4)*.94])
        if updated:
            field=np.maximum(field,np.maximum((m==3)*.96,(m==4)*.89))
        field=soft(field,1.6)[:,:,None]
        contrast=np.clip(base.astype('f')*[1.10,1.038,1.01]-6,0,255)
        out=rgb*(1-field)+contrast*field
        if updated:
            shade=np.clip((95.-cv.cvtColor(base,cv.COLOR_BGR2GRAY).astype('f'))/80,0,1)*soft(dil(m==4,40),9)*(m==5)
            out*=1-.47*soft(shade,3)[:,:,None]
        b.stdin.write(np.clip(out,0,255).astype('uint8').tobytes())
        padded=lambda x:cv.copyMakeBorder(cv.resize(x,(448,208),interpolation=cv.INTER_AREA),24,24,0,0,cv.BORDER_CONSTANT)
        footprint=np.maximum.reduce([dil(vehicle,16)*215,dil(solid,9)*225,dil(mech,9)*255])
        fields.append(padded(footprint))
        detail=np.maximum.reduce([dil(mech,9)*255,dil(p==4,4)*178,dil(m==8,8)*224,dil(m==9,8)*204,vehicle.astype('uint8')*90])
        regions.append(padded(detail))
    for enc in [a,b]:enc.stdin.close();assert enc.wait()==0
    np.savez_compressed(o/('pins.npz' if updated else 'axle.npz'),condition=np.stack(fields+[fields[-1]]*11),mechanics=np.stack(regions+[regions[-1]]*11))
if __name__=='__main__':build(*sys.argv[1:])

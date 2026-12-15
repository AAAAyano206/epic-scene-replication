"""Filter reflectance and measured height into a 6-slice texture array."""
import numpy as np,cv2 as cv
from pathlib import Path
A=Path('.runtime/night-run/assets')
O=Path(__file__).resolve().parent/'outputs'
def load(name):
    a=cv.imread(str(A/name),cv.IMREAD_UNCHANGED)
    return cv.resize(a,(1024,1024),interpolation=cv.INTER_AREA)
with open(O/'surface.bin','wb')as fp:
    col=load('asphalt_02_diff.jpg')[:,:,::-1]/255
    height=load('asphalt_02_disp.jpg')
    if height.ndim>2:height=height[:,:,0]
    h=height.astype('f')/255
    def write(c,d=1):
        x=np.empty((1024,1024,4),'f');x[:,:,:3]=c;x[:,:,3]=d
        (np.clip(x,0,1)*255+.49).astype('u1').tofile(fp)
    write(col,h)
    dx=(np.roll(h,1,1)-np.roll(h,-1,1));dy=(np.roll(h,1,0)-np.roll(h,-1,0))
    gr=np.dstack([.5+dx/(6*dx.std()),.5+dy/(6*dy.std()),.49+.15*(h-h.mean())/h.std()])
    write(gr,h)
    for a in ('dark_brick_wall_diff.jpg','large_sandstone_blocks_diff.jpg','pavement_02_diff_2k.jpg'):
        write(load(a)[:,:,::-1]/255)
    img=load('modern_evening_street.hdr')[:,:,::-1];write((img/(img+.3))**.5)

    # Channel 0 is skid density. Channel 1 records the deposition time.
    import motion, math
    mask=np.zeros((1024,1024,3),'f')
    for wheel in ('RL','RR','FL','FR'):
        prev=None
        for sec in np.arange(49.7,52.6,1/240):
            st=motion.at(sec)['red'];r=st['yaw']
            a=(1 if wheel[0]=='F' else -1)*1.325
            b=(1 if wheel[1]=='L' else -1)*.827
            pt=np.rint((np.array([st['x']+a*math.cos(r)-b*math.sin(r),st['y']+a*math.sin(r)+b*math.cos(r)])-[-42,97])*1024/38+512).astype(int)
            strength=st['brake']*st['wheels'][wheel]['slip']*(1 if wheel[0]=='R' else .5)
            if prev is not None:cv.line(mask,prev,pt,(strength,(sec-49)/4,.5),6)
            prev=pt
    write(cv.GaussianBlur(mask,(5,5),.88))


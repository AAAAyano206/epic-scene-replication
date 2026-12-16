"""Independent inspection lens. No picture-lock substitution or optical flow retiming."""
from pathlib import Path
import argparse
from stage import Scene,ROOT,N,cv,filmout,np
from optic import curve,perspective

def rig(s):
    pos=s.m['pos'];rot=s.m['rot']
    # Inspect the contact from ahead, the tyre from the outside and the landing from across the road.
    keys=[
        (0.,1.22,10.2,2.24,1.,2.11,.64,28),
        (1.07,1.19,7.42,2.37,1.01,1.89,.85,29),
        (1.61,1.16,7.26,2.68,1.04,1.63,.87,30),
        (2.53,1.05,8.7,4.82,1.3,1.39,.53,32),
        (4.31,-3.87,7.3,3.17,.01,.32,.81,32),
        (6.28,-3.13,2.26,1.23,-.72,.97,.49,33),
        (7.51,-2.58,1.82,.61,-.82,1.34,.455,31),
        (8.74,-2.81,2.57,.88,-.88,1.53,.37,36),
        (9.24,-3.76,3.15,1.45,-.72,1.51,.48,35),
        (9.89,-3.21,6.97,2.68,-.03,1.16,.98,35),
        (10.68,1.68,8.54,2.78,.28,.61,1.18,34),
        (11.75,6.03,5.95,2.16,.64,.02,1.1,32),
        (12.62,6.81,1.32,1.29,.22,.08,.97,36),
        (13.81,6.32,-2.16,.9,.04,.0,.91,32),
        (16.77,4.36,-5.41,.65,.11,.05,.85,29),
        (17.92,4.36,-5.41,.65,.11,.05,.85,29)]
    origin=pos[:,0].astype(float).copy();origin[:,2]=0.
    for k in range(2):
        x=np.arange(-42,43);a=np.exp(-.5*(x/13.)**2)
        origin[:,k]=np.convolve(np.pad(origin[:,k],42,mode='reflect',reflect_type='odd'),a/a.sum(),'valid')
    for i in range(len(s.cam)):
        v=curve(keys,i/120.)
        a=origin[i]+v[:3];b=origin[i]+v[3:6]
        if i>=1080:
            q=min(1.,(i-1080)/37.)
            extra=(pos[i,0,2]+rot[i,0,2,2]*.89-.89)*q
            a[2]+=.38*extra;b[2]+=.83*extra
        s.cam[i]=(a,b,v[6],perspective(a,b,v[6],32/15))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--at',nargs='+',type=int)
    p.add_argument('--destination',type=Path,default=ROOT/'screen')
    p.add_argument('--materials',type=Path,default=ROOT.parents[1]/'.runtime/harbor-assets')
    args=p.parse_args()
    path=args.destination;path.mkdir(exist_ok=True,parents=True)
    size=(1024,480)
    s=Scene(size,args.materials)
    rig(s)
    enc=filmout(path/'detail.mp4',*size,24,'16',threads=2) if not args.at else None
    for i in (args.at or range(N)):
        raw=s.render(i).read(components=3,alignment=1)
        rgb=np.frombuffer(raw,'u1').reshape(size[1],size[0],3)[::-1]
        if enc:enc.stdin.write(rgb.tobytes())
        else:cv.imwrite(str(path/f'{i:04}.jpg'),rgb[:,:,::-1])
    if enc:enc.stdin.close();assert enc.wait()==0
if __name__=='__main__':main()

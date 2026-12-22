"""Digitized 448-wide Light landmarks are guides, never used as measured output coordinates."""
import numpy as np,cv2 as cv,csv
from pathlib import Path
root=Path(__file__).resolve().parents[1]
src=root.parent/'2026-12-22-negative/outputs/final.mp4'
b=root.parent/'2026-12-22-bearing'
cv.setNumThreads(1)
anchors=np.loadtxt(root/'inputs/marks.csv',delimiter=',',skiprows=1)
names=['plate','lamp','hub','front','sill','lock','blue','yellow']
def points(t):
    ans={}
    for i,name in enumerate(names):
        k=1+2*i
        ans[name]=np.array([np.interp(t,anchors[:,0],anchors[:,j]) for j in [k,k+1]])
        if name=='yellow' and (9<=t<=25 or t>=61):ans[name][:]=0
    return ans
def state():
    return np.genfromtxt(root/'physics/state.csv',names=True,delimiter=',',dtype=None,encoding='utf8')
def clock():
    # Collapse the phase mismatch in the guide only. H3 always samples its own 96 frames.
    r=np.load(b/'refit/motion.npz')['rotation']
    angle=np.rad2deg(np.unwrap(np.arctan2(-r[:,2,0],r[:,2,2])))[::5]
    f=np.arange(96)
    tau=np.interp(angle,[0,5,35,70,90,112,130,153,165,180],[14,15,20,26,30,34,38,46,50,55])
    tau[:15]=np.arange(15)
    tau[45:]=np.interp(f[45:],[45,53,67,82,95],[55,61,72,84,95])
    tau=np.convolve(np.pad(tau,(2,2),mode='edge'),[.06,.22,.44,.22,.06],mode='valid')
    tau[:13]=f[:13];tau[93:]=f[93:]
    assert np.all(np.diff(tau)>0)
    return angle,tau
def gaussian(m,p,rx,ry,w=1.,angle=0.):
    x,y=p
    if x<1:return
    r=int(2.8*max(rx,ry))
    y0,y1=max(0,int(y)-r),min(208,int(y)+r)
    x0,x1=max(0,int(x)-r),min(448,int(x)+r)
    Y,X=np.ogrid[y0:y1,x0:x1]
    a,c=np.sin(angle),np.cos(angle)
    u=(X-x)*c+(Y-y)*a;v=(Y-y)*c-(X-x)*a
    z=m[y0:y1,x0:x1];np.maximum(z,w*np.exp(-.5*((u/rx)**2+(v/ry)**2)),out=z)
def pack(x):
    return np.pad(np.clip(255*x+.5,0,255).astype('uint8'),((24,24),(0,0)))
def support(hold):
    # Express world contacts in the car frame. Remap along the visible roof in Light.
    pose=np.load(b/'refit/motion.npz')
    point=np.stack([hold['contact_'+k+'_m'] for k in 'xyz'],axis=-1)
    v=point-pose['position_m'];v[:,2]-=hold['support_z_m']
    return np.einsum('ti,tij->tj',v,pose['rotation'])
def masks(t,i,phys,contact):
    pt=points(t);a,b,c=[np.zeros((208,448),'f') for _ in range(3)]
    for name,rx,ry,wt in [('plate',20,12,1),('hub',17,17,.9),('front',12,12,.85),('blue',18,10,.91),('yellow',16,9,.84),('lock',19,18,.96)]:
        # The front/near wheels are occluded during the earliest phase of the roll.
        if (name=='hub' and t<31) or (name=='front' and 16<t<34):continue
        gaussian(a,pt[name],rx,ry,wt)
    if 9<=i<=21:
        gaussian(b,pt['plate']+[-7,-25],23,20,np.exp(-.5*((i-14)/2.6)**2))
        gaussian(b,pt['sill'],22,10,np.exp(-.5*((i-17)/2.4)**2))
    tick=i*5
    if phys is None:return tuple(pack(x) for x in (a,b,c))
    speed=phys['speed_m_s'][tick]
    z=phys['roof_gap_m'][tick]
    past=phys['roof_deformation_m'][:tick+1]
    delta=max(0.,past[-1]-past[max(0,tick-5)])
    if i>=35:
        # Drive a narrow landing region, taper effect with gap and sliding speed.
        weight=np.clip((.016-z)/.014,.0,1.)*(.55+.45*np.clip(speed/16.,0,1))*(.35+.65*float(phys['roof_active'][tick]))
        if not np.isfinite(contact).all():contact=pt['sill']
        gaussian(b,contact,28,9,min(1.,weight+min(.45,delta*5)))
        if i>=40:gaussian(b,contact+[6,-13],34,14,min(.92,.32*weight+delta*6))
    if phys['side_deformation_m'][tick]>.0001 and t>=34:
        back=pt['lamp'];wheel=pt['hub'];front=pt['front']
        gaussian(c,back,22,15,.90)
        if t>=36:
            slope=np.arctan2(*(front-wheel)[::-1])
            gaussian(c,.51*wheel+.49*front+[-1,21],28,11,.96,slope)
    if t>=45 and past[-1]>.0001:
        # Once the support has settled, keep the already crushed window edge.
        gaussian(c,pt['sill']+[30,-14],23,8,.7/(1.+delta*20))
    return tuple(pack(x) for x in (a,b,c))
if __name__=='__main__':
    print(clock()[1].round(2))

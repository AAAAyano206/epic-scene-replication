"""A continuous, metre-scale moving head. Track the *next* threat before rising."""
import numpy as np
from pathlib import Path
keys=np.array([
# t, head xyz, target xyz, focal length, roll
[51,  345,566,2.05, 340,552,1, 29,-1.0],
[52,  346,586,1.18, 341,576,1, 25,-1.65],
[52.8,345,601,1.42, 340,592,1.1,22,-.8],
[53.6,343,616,3.65, 340,603,1.45,24,.65],
[54.4,342,628,5.85, 341,615,1.5,23.4,1.6],
[55.2,340,638,6.9,344,623,1.16,22.4,1.15],
[55.86,338,642.5,5.7,346,630,1.26,24,-.35],
[56.45,337,644.8,3.7,344.2,634,1.43,29,-1.45],
[56.8,335.6,646.2,3.95,340.3,636,1.55,26,-1.5],
[57.23,333.5,649.7,5.2,336.7,637.7,1.9,22.6,-.5],
[57.7,332.5,653.2,7.85,336.4,639,1.6,19.1,.3],
[58.17,332.8,654.9,7.32,343.7,641,1.7,22,1.4],
[58.62,334.1,655.5,4.9,349.5,644.3,1.26,28,2.4],
[58.97,335.3,657.3,3.86,348.2,645,1.37,32,1.3],
[59.42,335.7,660.8,4.6,344.4,649.5,2.05,27.7,-1.65],
[59.93,335.9,665,7.47,343.45,652.2,1.7,23,-2.3],
[60.65,337,669,12.1,345.8,652.3,1.6,22,-1.35],
[61.42,339,670,17.7,348,652.2,1.3,19.6,.5],
[62.25,342,664,24.9,354,650.4,1.3,19.5,1.4],
[63.05,351,656,29.2,368,645,1.3,22,.9],
[64,  366,650,30,389,642,1.25,24,.2]
],float)
def curves(t):
    i=np.clip(np.searchsorted(keys[:,0],t)-1,0,len(keys)-2)
    dt=np.diff(keys[:,0])
    m=np.gradient(keys[:,1:],keys[:,0],axis=0)
    q=(t-keys[i,0])/dt[i]
    return keys[i,1:]*(1+2*q)*(1-q)**2+keys[i+1,1:]*(3-2*q)*q*q+dt[i]*q*(1-q)*((1-q)*m[i]-q*m[i+1])
def hero(state,t,events,original=None):
    p=curves(t);eye=p[:3];aim=p[3:6];mm,r=p[-2:]
    for stamp in [56.5333333,58.904167]:
        d=t-stamp
        if 0<d<1:
            w=np.exp(-7*d)
            eye[2]+=.098*w*np.sin(d*43);r+=1.28*w*np.sin(d*48)
            aim[0]+=.16*w*np.sin(d*31)
    return eye,aim,mm,r
def mat(pos,aim,mm,angle):
    front=aim-pos;front/=np.linalg.norm(front)
    right=np.cross(front,[0,0,1]);right/=np.linalg.norm(right)
    up=np.cross(right,front);a=np.deg2rad(angle)
    M=np.eye(4);M[:3,3]=pos
    M[:3,0]=right*np.cos(a)+up*np.sin(a);M[:3,1]=up*np.cos(a)-right*np.sin(a);M[:3,2]=-front
    return M
if __name__=='__main__':
    import sys
    st=np.load(sys.argv[1])['state']
    P=[hero(st,i/120,None) for i in range(6120,7680)]
    world=np.stack([mat(*p) for p in P])
    lens=np.array([p[2] for p in P])
    np.savez(sys.argv[2],world=world,lens=lens)
    a=st[6120:7680,[0,1,2,11,12],:3]+[0,0,1.15]
    v=a-world[:,None,:3,3];view=v@world[:,:3,:3]
    uv=.5+view[:,:,:2]/-view[:,:,2:3]*lens[:,None,None]/[36,-15.75]
    print('nearest centre',np.linalg.norm(v,axis=-1).min())
    for i in [0,120,250,420,550,640,664,680,710,793,900,940,949,985,1030,1100,1270,1450,1559]:
        print(i+6120,uv[i].round(2).flatten())

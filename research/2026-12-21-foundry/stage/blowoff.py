"""Shear-driven road mist at metal-to-road roof contact, in metres."""
import numpy as np
from fragments import basis

def blowoff(plume,source):
    history=np.load(source/'history.npz')
    states=np.load(source/'state.npz')['state']
    rng=np.random.default_rng(81022)
    drops=[]
    for j,name in [(11,'police8'),(12,'police9')]:
        loads=history[name+'_reaction_n']
        crush=history[name+'_compression_m']
        for i in np.flatnonzero(np.max(loads,axis=1)>20000):
            car=states[i,j];v=(states[i+1,j,:3]-states[i-1,j,:3])*60.
            speed=np.linalg.norm(v[:2])
            if speed<1.45 or np.cos(car[5])>-.7:continue
            R=basis(car)
            for k,side in enumerate([-.66,.66]):
                power=min(1.,max(0.,(loads[i,k]-16000)/44000))*min(1.,speed/5.)
                if power<.04:continue
                for _ in range(int(24*power)+1):
                    p=car[:3]+R @ [side,rng.uniform(-.73,.51),1.47-crush[i,k]]
                    if p[2]>.25:continue
                    p[2]=rng.uniform(.028,.09)
                    w=.32*v+rng.uniform(0,2.75)*R[:,0]*np.sign(side)
                    w+=rng.normal(0.,[1.73,1.43,.0]);w[2]=rng.uniform(.24,1.59)
                    drops.append([i,*p,*w,rng.uniform(.41,1.12),rng.uniform(.061,.147),rng.uniform(.44,1.24),.068*power,1])
    if drops:plume.a=np.vstack([plume.a,np.array(drops,'f')])
    return len(drops)

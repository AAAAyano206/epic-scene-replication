"""Prescribed forward motion, dynamic heave/pitch/roll with four yielding pillars.
SI throughout. Positive compression is down. This is a reduced-order shot model.
"""
import numpy as np,csv
from pathlib import Path
D=Path(__file__).resolve().parents[1]
C=D.parent/'2026-12-23-coast'
camera=np.genfromtxt(C/'evidence/camera.csv',delimiter=',',names=True)
hist=np.genfromtxt(D.parent/'2026-12-22-keelson/physics/hold.csv',delimiter=',',names=True)
X=np.array([-.61,.61,-.61,.61]);Y=np.array([-.86,-.86,.81,.81])
J=np.stack([np.ones(4),X,Y],axis=1)
def solve():
    mass=1760.
    inertia=np.array([mass,785.,2950.])
    q=np.array([-.119,.120,-.033])
    v=np.array([3.86,-.59,.17])
    k=np.array([1.18,1.10,1.28,1.21])*1e6
    yield0=np.array([18,15,21,17])*1000.
    hard=136000.
    p=np.zeros(4)
    h=1/1440
    out=[];last=np.zeros(4);energy=0.
    for tick in range(195,480):
        summed=np.zeros(4)
        for j in range(12):
            t=tick+j/12
            s=np.interp(t,np.arange(480),hist['speed_m_s'])
            pos=np.interp(t/5,camera['frame'],camera['car_m'])+Y
            road=.0024*np.sin(3.82*pos+X)+.0021*np.sin(8.16*pos-X)
            for seam in (1.8,8.24,14.68):
                road+=.010*np.exp(-((pos-seam)/.102)**2)
            comp=J@q+road
            trial=k*(comp-p)
            dp=np.maximum(0.,(trial-yield0-hard*p)/(k+hard))
            p+=dp
            energy+=np.dot(dp,yield0+hard*p)
            e=comp-p
            rate=J@v+(road-last)/h if tick>195 or j else J@v
            last=road
            force=np.where(e>0,np.maximum(0.,k*e+6800*rate),0.)
            # Traction at the roof induces a pitching moment. Longitudinal
            # speed is deliberately replayed, never obtained from these forces.
            drag=min(.49*force.sum(),mass*5.8)
            torque=np.array([mass*9.81,-1480*v[1],.56*drag-2700*v[2]])
            v+=(torque-J.T@force)/inertia*h
            q+=v*h
            summed+=force/12
        out.append([tick,s,*q,*v,*p,*summed,energy])
    return np.array(out)
def export():
    a=solve()
    assert np.isfinite(a).all() and (np.diff(a[:,8:12],axis=0)>=0).all()
    with (D/'evidence/support.csv').open('w') as f:
        wr=csv.writer(f,lineterminator='\n')
        wr.writerow('tick speed heave roll pitch vz rollrate pitchrate rear_l_m rear_r_m front_l_m front_r_m rear_l_n rear_r_n front_l_n front_r_n work_j'.split())
        wr.writerows(a)
    print('plastic_m',a[-1,8:12],'work',a[-1,-1],'peak kN',np.max(a[:,12:16].sum(1))/1e3)
    for r in a[::5][:22]:print(int(r[0]/5),np.round(r[2:5]*1000,2),np.round(r[12:16]/1000,1))
if __name__=='__main__':export()

"""Register the palms with the single left-hand steering rim. Units are metres."""
import numpy as np
from pathlib import Path
import json
stock=np.array([-.47,.49,1.12])
hub=np.array([-.47,.347,1.141])
def register(part):
    # Rest landmarks sampled on the skinned MakeHuman wrists. Blend over both forearms.
    x,y,z=part[:,:3].copy().T
    w=np.clip((y-.008)/.31,0.,1.)
    w=w*w*(3.-2.*w)*np.clip((z-.83)/.18,0.,1.)
    for side,palm in [(-1,[-.678,.424,1.120]),(1,[-.334,.421,1.126])]:
        # palms at ten and two, fingers on the far side, wrists nearer to the chest
        goal=stock+[side*.161,.003,.091]
        hit=((x+.47)*side>0)&(w>0)
        q=part[hit,:3]-palm
        q[:,1]*=.86
        v=q+goal
        # A palm cannot lie wholly inside the torus. Displace buried skin to its surface.
        delta=v-stock;d=np.linalg.norm(delta[:,[0,2]],axis=1)
        nearest=stock+delta*np.column_stack((.185/d,np.zeros_like(d),.185/d))
        t=v-nearest;distance=np.linalg.norm(t,axis=1)
        k=(distance<.0223)&(y[hit]>.328)
        v[k]=nearest[k]+t[k]*(.0223/np.maximum(distance[k,None],.00001))
        part[hit,:3]+=(v-part[hit,:3])*w[hit,None]
    # Telescopic column. Bend the elbows down as reach decreases.
    part[:,:3]+=(hub-stock)*w[:,None]
    part[:,2]-=.078*(4.*w*(1.-w))
    return part
def wheel_role(fixed):
    # Locate the uniquely sized torus, then the hub and three spoke meshes in the locked package.
    x,y,z=fixed[:,:3].T
    tube=np.hypot(np.hypot(x+.47,z-1.12)-.185,y-.49)
    hit=np.flatnonzero(np.isclose(tube,.022,atol=1e-5))
    assert len(hit)==2880 and hit[-1]-hit[0]==2879
    i=hit[0]
    # 48 x 10 quads plus the hub (20 sectors) and spokes (3 x 10 sectors).
    j=i+2880+12*50
    fixed[i:j,9]=47.
    fixed[i:j,:3]+=hub-stock
    # Collapsible column and stalks. Preserve the dashboard-side mounting point.
    col=fixed[j:j+144,:3]
    col+=np.clip((.66-col[:,1])/.118,0,1)[:,None]*(hub-stock)
    fixed[j+144:j+144+192,:3]+=hub-stock
    return fixed
def turn(steering):
    return np.clip(steering*7.7,-.612,.612)
if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    d=np.load(root/'cabin/cabin.npz')
    m=np.load(root/'physics/motion.npz')
    hand=d['driver'];q=register(hand.copy());wheel_role(d['fixed'])
    out=[]
    for side in [-1,1]:
        mask=(hand[:,1]>.37)&(hand[:,2]>.91)&(hand[:,6]>.36)&((hand[:,0]+.47)*side>0)
        def dist(a,centre):
            u=a[mask,:3]-centre
            return np.hypot(np.linalg.norm(u[:,[0,2]],axis=1)-.185,u[:,1])-.022
        before=dist(hand,stock);after=dist(q,hub)
        out.append(dict(side=side,closest_before_mm=round(1000*before.min(),3),closest_after_mm=round(1000*after.min(),3),
                        points_within_1_mm=int((np.abs(after)<.001).sum())))
        assert after.min()>-.0001 and after.min()<.001
    report=dict(geometry=out,frames=len(m['pos']),max_rim_angle_deg=float(np.rad2deg(np.abs(turn(m['steering'][:,0,0])).max())),hub_m=hub.tolist(),
                interpretation='Expanded mesh vertex samples before rotation. Rim and grip share the same rigid column transform for all frames. No fingertip forces or biomechanics.')
    print(report)
    (root/'evidence/grip.json').write_text(json.dumps(report,indent=2)+'\n')

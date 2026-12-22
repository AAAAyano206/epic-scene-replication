"""Build sparse, object-relative correspondences for the denoiser, never for RGB."""
from pathlib import Path
import sys, numpy as np, json, hashlib
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'evolve'))
from fields import build,K,R
from camera import adjust

def tracks():
    _,uv,marks=build()
    uv=adjust(uv,marks)
    occ=np.load(D/'geometry/occlusion.npz')
    z=np.load(D/'geometry/target.npz')
    st=np.genfromtxt(R/'g1/inputs/load/control.csv',names=True,delimiter=',')
    ph=np.genfromtxt(K/'evidence/phase.csv',names=True,delimiter=',')
    f=np.minimum(95,np.rint(np.arange(32)*17/5).astype(int))
    vis=occ['score'][f].astype(float).clip(0,1)
    vis[:,:4]=occ['wheel_edge_visible_fraction'][f]
    points=(uv[f]+[.5,72.5])/16-.5
    state=np.zeros((32,29),int)
    # Trip, roof loading, stable inverted slide, and permanent door crease are different events.
    state[:,:4]=np.searchsorted([17,39,48],f)[:,None]
    state[:,4:8]=(f>=41)[:,None]
    state[:,8:22]=np.searchsorted([40,47],f)[:,None]
    state[:,22:]=(f>=17)[:,None]
    return points,vis,state,f,st['load_index'][f],st['permanent_crush_index'][f],ph['roll_deg'][f],z['edge']

def make():
    points,vis,state,f,load,damage,roll,edges=tracks()
    parent=D/'g5/evidence/revise-diagnosis.json'
    diag=json.loads(parent.read_text())
    assert diag['media']['sha256']==hashlib.sha256((D/'g5/outputs/revise.mp4').read_bytes()).hexdigest()
    severity={p['code']:p['severity']/100 for p in diag['ranked_problems']}
    mass=np.repeat([severity[k] for k in ('wheel_structure_continuity','rear_identity_continuity','roof_contact_readability','old_damage_continuity')],[4,4,14,7])
    out=[]
    for i in range(6,28):
        for j,(x,y) in enumerate(points[i]):
            if vis[i,j]<.12:continue
            for k in range(max(5,i-3),min(29,i+4)):
                if k==i or state[k,j]!=state[i,j] or vis[k,j]<.20:continue
                if 8<=j<22 and abs(damage[i]-damage[k])>.02:continue
                if j>=22 and f[i]<47:continue
                angle=np.deg2rad(roll[k]-roll[i])
                if abs(angle)>.94:continue
                c,s=np.cos(angle),np.sin(angle)
                radius=[2.25,2.7,1.45,1.65][int(np.searchsorted([4,8,22],j,side='right'))]
                for b in range(round(y)-4,round(y)+5):
                    for a in range(round(x)-4,round(x)+5):
                        if not (0<=a<84 and 0<=b<48):continue
                        dx,dy=a-x,b-y
                        u,v=np.rint(points[k,j]+[c*dx-s*dy,s*dx+c*dy]).astype(int)
                        if not(0<=u<84 and 0<=v<48):continue
                        w=np.exp(-.5*(dx*dx+dy*dy)/radius**2-.46*(abs(i-k)-1))
                        w*=vis[i,j]*vis[k,j]*mass[j]
                        if 8<=j<22:w*=1-min(1,load[i])*.87
                        if w>.03:out.append(((i*48+b)*84+a,(k*48+v)*84+u,w,j))
    a,b,w,p=np.array(out).T
    assert len(w)>500
    dest=D/'g6/programs'
    np.savez_compressed(dest/'memory.state.npz',dst=a.astype('i8'),src=b.astype('i8'),weight=w.astype('f'),part=p.astype('i4'))
    meta=dict(measurement=diag['media']['sha256'],source='g5/revise',severity=severity,
              links=len(w),tokens=len(set(a)),groups=np.histogram(p,[0,4,8,22,29])[0].tolist(),
              sample_frames=f.tolist(),load=load.tolist(),permanent=damage.tolist())
    (dest/'memory.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(meta['links'],meta['tokens'],meta['groups'])
if __name__=='__main__':make()

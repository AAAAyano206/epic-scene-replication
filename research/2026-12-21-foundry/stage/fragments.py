"""World-space secondary chips from hard contacts, side glazing and roof skid.
The particles do not alter the rigid-body cache. No laminated windshield spray.
"""
import json
from pathlib import Path
import numpy as np

def basis(a):
    y,x,u=a[3:6]
    c,s=np.cos([y,x,u]),np.sin([y,x,u])
    return np.array([[c[0],-s[0],0],[s[0],c[0],0],[0,0,1]]) @ np.array(
        [[1,0,0],[0,c[1],-s[1]],[0,s[1],c[1]]]) @ np.array(
        [[c[2],0,s[2]],[0,1,0],[-s[2],0,c[2]]])

class Scatter:
    def __init__(self,source):
        root=Path(source)
        state=np.load(root/'physics/state.npz')['state'].astype(float)
        panes=np.load(root/'structure/structure-cache.npz')
        rng=np.random.default_rng(872044)
        self.sources=[]
        v=np.gradient(state[:,:,:3],axis=0)*120
        rows=[]
        def emit(i,origin,base,n,kind,spread,vertical,radius):
            self.sources.append((int(i),kind,int(n),np.round(origin,4).tolist()))
            for _ in range(n):
                vel=rng.normal(0,[spread,spread,0])+base*rng.uniform(.27,.97)
                vel[2]=rng.uniform(*vertical)+.2*base[2]
                p=origin+rng.normal(0,[.055,.055,.045])
                p[2]=max(.025,p[2])
                rows.append([i+rng.integers(0,3),kind,*p,*vel,rng.uniform(*radius),rng.uniform(0,6.28),rng.uniform(8,61),rng.uniform(.15,.45)])
        for e in json.loads((root/'physics/events.json').read_text()):
            if e['t']<51 or e['a']!='vault':continue
            i=round(e['t']*120)
            j=list(map(str,panes['names'])).index(e['b'])
            m=min(1.,e['impulse']/13500.)
            emit(i,np.array(e['point']),v[i-1,j],int(44+68*m),0,3.6,(1.,4.7),(.009,.047))
            emit(i,np.array(e['point']),v[i-1,j],int(15+33*m),2,4.6,(.22,2.8),(.003,.013))
        for j in (11,12):
            slot=list(panes['vehicle_indices']).index(j)
            for k,label in enumerate(panes['pane_names']):
                i=int(panes['fracture_frame'][slot,k])
                if i<6120 or not label.startswith('side_'):continue
                a=state[i,j]
                # Use pane centres, not the early mechanical contact on the skirt.
                side=-1 if label[5]=='l' else 1
                p=a[:3]+basis(a) @ [side*.925,.43 if label[-1]=='f' else -.67,1.08]
                if p[2]<-.08:continue
                p[2]=max(.06,p[2])
                emit(i,p,v[i-1,j]+basis(a) @ [2.*side,0,0],64,1,2.4,(.55,3.95),(.005,.022))
            roof=np.array([[x,y,1.47] for x in (-.61,.61)for y in (-.85,.64)])
            for i in range(6784 if j==11 else 7064,7550,2):
                a=state[i,j]
                if np.cos(a[5])>-.55 or np.linalg.norm(v[i,j,:2])<3.4:continue
                pts=a[:3]+roof @ basis(a).T
                p=pts[pts[:,2].argmin()].copy()
                if not -.05<p[2]<.069:continue
                p[2]=.023
                emit(i,p,v[i,j],5,2,2.1,(.18,1.48),(.002,.008))
        a=np.array(rows)
        self.birth=a[:,0].astype(int)
        self.kind=a[:,1].astype(int)
        self.size,self.phase,self.spin,self.life=a[:,8:].T
        p=a[:,2:5].copy();vel=a[:,5:8].copy()
        self.samples={}
        dt=1/240
        for i in range(int(self.birth.min()),7680):
            age=(i-self.birth)/120
            alive=(age>=0)&((self.kind!=2)|(age<self.life))
            r=np.where(alive)[0]
            self.samples[i]=(r,p[r].astype('f'),vel[r].astype('f'))
            for _ in range(2):
                vel[r,2]-=9.81*dt
                vel[r]*=np.exp(-dt*(.36+.047*np.linalg.norm(vel[r],axis=1)))[:,None]
                p[r]+=vel[r]*dt
                hit=r[(p[r,2]<.009)&(vel[r,2]<0)]
                p[hit,2]=.009
                vel[hit,2]*=-.33
                vel[hit,:2]*=.66
    def apply(self,i,img,dist,mat,f):
        import cv2 as cv
        if i not in self.samples:return img,0
        r,p,v=self.samples[i]
        xyz=(p-mat[:3,3]) @ mat[:3,:3]
        dep=-xyz[:,2]
        xy=xyz[:,:2]/np.maximum(dep[:,None],.2)*[f,-f]+[672,294]
        x,y=np.floor(xy).astype(int).T
        ok=(dep>.85)&(x>=2)&(x<1342)&(y>=2)&(y<586)
        select=np.where(ok)[0]
        select=select[dep[select]<dist[y[select],x[select]]+.018]
        if not len(select):return img,0
        # Use sub-pixel shutter integration only on the chips. No screen-space history.
        out=img.copy()
        for k in select[np.argsort(-dep[select])]:
            j=r[k];t=(i-self.birth[j])/120
            kind=self.kind[j]
            rad=self.size[j]*f/dep[k]
            if kind!=2 and rad<.31:continue
            travel=v[k] @ mat[:3,:3]
            screen=(travel[:2]+xyz[k,:2]*travel[2]/dep[k])*[1,-1]*f/dep[k]
            speed=np.linalg.norm(v[k])
            angle=self.phase[j]+self.spin[j]*min(t,1.5)
            l=float(np.clip(rad,.48,5.))
            if kind==2:
                colour=(37,174,255)
                intensity=(1.-t/self.life[j])**1.55*.83
                trail=screen*.012
            else:
                glint=max(0.,np.cos(angle))**14
                shade=(36+46*abs(np.sin(angle))) if kind==0 else (85+147*glint)
                colour=(shade*1.04,shade,shade*.92)
                intensity=min(1.,rad*1.2)*(.88 if kind==0 else .39+.52*glint)
                if speed<.6:intensity*=.7
                trail=screen*.005+l*np.array([np.cos(angle),np.sin(angle)])
            if intensity<.035:continue
            a=xy[k];b=a-np.clip(trail,-14,14)
            lo=np.maximum(np.floor(np.minimum(a,b)-l-2).astype(int),0)
            hi=np.minimum(np.ceil(np.maximum(a,b)+l+2).astype(int),[1344,588])
            roi=out[lo[1]:hi[1],lo[0]:hi[0]]
            mask=np.zeros(roi.shape[:2],np.uint8)
            cv.line(mask,tuple(np.rint((a-lo)*16).astype(int)),tuple(np.rint((b-lo)*16).astype(int)),255,max(1,round(l*.85)),cv.LINE_AA,4)
            alpha=mask*(intensity/255.)*(dist[lo[1]:hi[1],lo[0]:hi[0]]>=dep[k]-.018)
            roi[:]=np.clip(roi+(np.array(colour)-roi)*alpha[...,None]+.5,0,255)
        return out,len(select)

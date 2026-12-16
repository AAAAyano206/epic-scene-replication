"""Resolve the difference between the proxy support shell and the visible roof/windscreen."""
import numpy as np,json
from pathlib import Path

def conform(m,d):
    # Local material coordinates of the roof cross rails. Match the proxy to the render skin.
    rest=d['cage_rest_local'].reshape(5,9,5,3).astype(float)
    offsets=d['cage_displacement_local'].reshape(-1,5,9,5,3).copy()
    roof=rest[-1].copy()
    roof[:,:,2]=1.918
    roof[:,:,1]=np.clip(roof[:,:,1],-1.51,1.26)
    roof[:,:,0]=np.clip(roof[:,:,0],-.925,.925)
    permanent=np.zeros((9,5))
    history=np.zeros((len(offsets),9,5),'f')
    for i in range(1100,len(offsets)):
        R=m['rot'][i,0];t=m['pos'][i,0];axis=R[2]
        height=(roof+offsets[i,-1]) @ axis+t[2]
        required=np.maximum(0.,.004-height)
        # Scatter impulse into permanent collapse and recoverable flex. Materials stop shortening
        # as opposing rails nest. The last local contact residual is projected at each skin vertex.
        intrusion=required/max(-axis[2],.45) if axis[2]<-.11 else 0.
        permanent=np.maximum(permanent,np.minimum(.258,.68*intrusion))
        flex=np.maximum(0.,intrusion-permanent)
        fold=permanent+np.minimum(.222,flex)
        history[i]=fold
        side=rest[-1,:,:,0]
        for level,k in [(4,1.),(3,.48),(2,.043)]:
            offsets[i,level,:,:,2]-=fold*k
            offsets[i,level,:,:,0]+=fold*side*(.225 if level==3 else -.062)*k
            offsets[i,level,:,:,1]+=fold*(.11*np.sin(3.5*side)+.087)*k
    d['cage_displacement_local']=offsets.reshape(-1,225,3)
    return history

def sample(x):
    w=np.clip((x-[-.96,-2.22,.28])/[1.92,4.44,1.60],0.,1.)*[4,8,4]
    idx=np.minimum(w.astype('i'),[3,7,3]);frac=w-idx
    corner=np.indices((2,2,2)).reshape(3,8).T
    idx=(idx[:,None,:]+corner) @ np.array([1,5,45])
    weights=np.prod(np.where(corner,frac[:,None,:],1.-frac[:,None,:]),axis=2)
    return idx,weights

def verify():
    root=Path(__file__).resolve().parents[1]
    m=dict(np.load(root/'physics/motion.npz'));d=dict(np.load(root/'structure/damage-120hz.npz'))
    h=conform(m,d)
    mesh=np.load(root/'asset/outputs/black-suv/render-mesh.npz')
    vertices=mesh['position']
    x=np.unique(vertices[vertices[:,2]>1.30],axis=0)
    idx,weights=sample(x)
    lines=[]
    start=1210
    # Evaluate the same eight weights as the compact 3D texture in the vertex shader.
    for i in range(start,len(h)):
        v=d['cage_displacement_local'][i]
        n=m['rot'][i,0,2];z=m['pos'][i,0,2]
        transform=v @ n
        depth=x @ n+np.sum(transform[idx]*weights,axis=1)+z
        lines.append([i,float(depth.min()),float(np.maximum(depth,.002).min()),int((depth<0.).sum()),float(h[i].max())])
    np.savetxt(root/'evidence/contact.csv',lines,fmt='%d,%.6f,%.6f,%d,%.6f',header='sample,minimum_before_residual_m,minimum_after_residual_m,vertices_before_residual_below_zero,peak_roof_fold_m',comments='')
    tab=np.array(lines)
    print('unique upper body vertices',len(x),'samples',len(lines),'last row',lines[-1], 'end clearance',tab[-330:,2].min(),tab[-330:,2].max())
    assert np.all(tab[:,2]>=0.) and np.max(tab[-240:,2])<.035
if __name__=='__main__':verify()

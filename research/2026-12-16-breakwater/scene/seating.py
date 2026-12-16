"""Resolve the difference between the proxy support shell and the visible roof/windscreen."""
import numpy as np,json
from pathlib import Path

def conform(m,d):
    delta=m['coupled_cage_local']-m['cage_rest_local'][None,:,:]
    assert np.max(np.abs(m['cage_displacement_local']-delta))<2e-5
    d['cage_displacement_local']=m['cage_displacement_local']
    return (-delta[:,-45:,2]).reshape(-1,9,5)
def sample(x):
    w=np.clip((x-[-.96,-2.22,.28])/[1.92,4.44,1.60],0.,1.)*[4,8,4]
    idx=np.minimum(w.astype('i'),[3,7,3]);frac=w-idx
    corner=np.indices((2,2,2)).reshape(3,8).T
    idx=(idx[:,None,:]+corner) @ np.array([1,5,45])
    weights=np.prod(np.where(corner,frac[:,None,:],1.-frac[:,None,:]),axis=2)
    return idx,weights

def verify():
    root=Path(__file__).resolve().parents[1]
    m=dict(np.load(root/'physics/motion.npz'));d={}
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

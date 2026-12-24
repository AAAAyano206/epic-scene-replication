"""Convert actual Cycles passes into latent masks and visible-surface correspondences."""
from pathlib import Path
import sys, OpenEXR, numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from PIL import Image
root=Path(sys.argv[1]); dest=root/'maps'
dest.mkdir(exist_ok=True)
def read(k,i):
    with OpenEXR.File(str(root/'out/geo'/f'{k}-{i:04}.exr'),separate_channels=True) as f:
        c=f.channels()
        return np.stack([c[a].pixels for a in ('XYZ' if 'X' in c else 'RGB')],axis=-1)
def save(path,v):
    Image.fromarray(np.rint(np.clip(v,0,1)*255).astype('uint8')).save(dest/path)
def make(i):
    ob=read('IndexOB',i)[:,:,0].astype(int)
    mat=read('IndexMA',i)[:,:,0].astype(int)
    car=ob>0
    pos=read('Position',i); norm=read('Normal',i)
    light=read('Image',i).mean(2)
    # One soft band around the physical silhouette, measured at 1024 pixels.
    save(f'mask{i}.png',nd.gaussian_filter(nd.maximum_filter(car,17).astype(float),3))
    save(f'id{i}.png',np.take(np.array([[0,0,0],[.31,.38,.53],[.2,.58,.96],[.12,.86,.72],[.96,.62,.19],[.93,.94,.94],[.9,0,0],[.98,.34,.39]]),mat,axis=0))
    # Known gray-surface irradiance under the same directional lamp, per view.
    pavement=(~car)&(pos[:,:,2]<.01)&(np.abs(pos[:,:,:2]).max(2)<5)
    normlit=np.percentile(light[pavement],85)
    ratio=np.clip(nd.gaussian_filter(light/normlit,1.9),0,1.2)
    shadow=nd.gaussian_filter(np.clip((1-ratio)*1.35,0,1)*pavement,2)
    save(f'shadow{i}.png',shadow)
    save(f'light{i}.png',ratio)
    # Do not assume a material label for a missing submesh.
    print(i,car.sum(),np.unique(mat),round(normlit,3),int((shadow>.5).sum()),flush=True)
    return ob,pos,norm
def pairs(allviews,scale):
    # Search in world space on the same mesh, checking both visibility and normals.
    entries=[]
    for ob,pos,norm in allviews:
        step=int(8/scale)
        if step*scale!=8: raise ValueError(scale)
        y,x=np.nonzero(ob[step//2::step,step//2::step])
        idx=y*(1024//step)+x
        v=(y*step+step//2,x*step+step//2)
        entries.append((idx,ob[v],pos[v],norm[v]))
    for i,(di,do,dp,dn) in enumerate(entries):
        matches=[]
        for j,(si,so,sp,sn) in enumerate(entries):
            if i==j:continue
            # Mesh ID contributes a large categorical cost. Near edges reject
            # candidates with incompatible surface normals or non-mutual match.
            src=np.c_[sp,so]; dst=np.c_[dp,do]
            dist, ix=cKDTree(src).query(dst)
            back=cKDTree(dst).query(src)[1]
            valid=(dist<.065)&(back[ix]==np.arange(len(di)))&((dn*sn[ix]).sum(1)>.84)
            matches.append(np.stack([di[valid],np.full(valid.sum(),j+1),si[ix[valid]],dist[valid]],axis=1))
        rows=np.concatenate(matches)
        rows=rows[rows[:,3].argsort()]
        rows=rows[np.unique(rows[:,0],return_index=True)[1]]
        np.savez_compressed(dest/f'links{i}-{scale}.npz',ix=rows[:,:3].astype(np.int32),dist=rows[:,3].astype(np.float32),size=len(di))
if __name__=='__main__':
    views=[make(i) for i in range(1,7)]
    for scale in (1,2):pairs(views,scale)

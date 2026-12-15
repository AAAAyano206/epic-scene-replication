"""Measure the separation of the polygon skins, including the post-impact shapes."""
import numpy as np,ctypes as C,json
import take,route,motion,sys
P=take.O
lib=C.CDLL('.runtime/night-run/skin.dylib')
lib.skin.argtypes=[C.c_void_p,C.c_int,C.c_void_p,C.c_int,C.c_int,C.c_float,C.c_float,C.c_void_p]
lib.skin.restype=None
ranges=take.desc['triangles']
verts=np.memmap(P/'night.bin',offset=16+8*len(ranges),dtype='f',mode='r',shape=(sum(x[1]for x in ranges),3,8))
def measure(t,idx,scale=150):
    ev=take.events[idx]
    track=np.zeros((32+(len(take.parts)+len(take.particles))*4,4),'f')
    track[32:].reshape(-1,4,4)[:]=np.eye(4)
    take.sample(t,take.camera.shotid(t),track)
    pose=track[32:].reshape(-1,4,4)
    world=take.R(z=route.frame(ev['s'])[2]+np.pi/2*idx)
    center=np.array([ev['x'],ev['y'],0])
    surfaces=[]
    for n,tag in enumerate(ev['actors']):
        ny,nx=2*scale,6*scale
        skin=np.full((ny,nx),-100,'f')
        for j,m in enumerate(take.parts):
            if not m['name'].startswith(tag+'.'):continue
            rot=pose[j].T.copy();i=int(rot[3,3]);a,b=ranges[i]
            rot[:3,3]-=center
            transform=np.ascontiguousarray(world.T@rot[:3,:],dtype='f')
            lib.skin(verts[a:].ctypes.data,b,transform.ctypes.data,nx,ny,scale,-1 if n==0 else 1,skin.ctypes.data)
        surfaces.append(skin)
    gap=-(surfaces[0]+surfaces[1]);iz,iy=np.unravel_index(np.argmin(gap),gap.shape)
    xyz=center+world@np.array([.5*(surfaces[1][iz,iy]-surfaces[0][iz,iy]),(iy-nx/2)/scale,iz/scale])
    return float(gap.min()),xyz.tolist(),float(np.count_nonzero(gap<0)/scale**2)
if __name__=='__main__':
    rows=[]
    for i,e in enumerate(take.events):
        for dt in [-.16,-.075,-.025,0,.01,.017,.035,.045,.06,.08,.09,.12,.17,.23,.3]:
            t=e['t0']+dt
            gap,xyz,area=measure(t,i)
            print(round(t,4),round(gap,4),np.round(xyz,3),round(area,5))
            rows.append(dict(t=t,gap_m=gap,position=xyz,overlap_area_m2=area))
    (P.parent/'logs'/'skin.json').write_text(json.dumps(rows,indent=1))


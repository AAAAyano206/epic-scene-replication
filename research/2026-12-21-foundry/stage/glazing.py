"""Split overly long pane triangles and arrest spin as fragments meet the road."""
import numpy as np
import bpy
from types import MethodType

def shard_mesh(batch,seed):
    rng=np.random.default_rng(seed)
    tri=batch.initial_centres[:,None,:]+batch.relative
    origin=np.arange(len(tri))
    for _ in range(7):
        length=np.linalg.norm(tri-np.roll(tri,-1,axis=1),axis=2)
        select=np.where(length.max(axis=1)>.057)[0]
        if not len(select) or len(tri)>4200:break
        first=length[select].argmax(axis=1)
        a,b,c=[tri[select,(first+j)%3] for j in range(3)]
        mid=a+(b-a)*rng.uniform(.42,.58,(len(a),1))
        tri[select]=np.stack([a,mid,c],axis=1)
        tri=np.concatenate([tri,np.stack([mid,b,c],axis=1)])
        origin=np.r_[origin,origin[select]]
    count=len(tri)
    centre=tri.mean(1)
    relative=tri-centre[:,None,:]
    size=np.linalg.norm(relative,axis=2).max(1)
    relative*=np.minimum(1.,.029/np.maximum(size,1.e-6))[:,None,None]
    batch.initial_centres=centre
    batch.relative=relative
    batch.velocity=batch.velocity[origin]+rng.normal(0,[.66,.66,.48],(count,3))
    batch.axis=rng.normal(size=(count,3));batch.axis/=np.linalg.norm(batch.axis,axis=1)[:,None]
    batch.spin=batch.spin[origin]*rng.uniform(.76,1.6,count)
    mesh=batch.obj.data
    mesh.clear_geometry()
    mesh.from_pydata(tri.reshape(-1,3).tolist(),[],np.arange(count*3).reshape(-1,3).tolist())
    mesh.update()
    return count

def install(base,cars,cache):
    from pathlib import Path
    import inspect
    if not base.fragments:raise RuntimeError('No pane batches found')
    old=type(base.fragments[0]).apply
    from textwrap import dedent
    code=dedent(inspect.getsource(old))
    exp='angle = self.spin * np.minimum(t, 3.6)'
    assert exp in code
    code=code.replace(exp,'''stop = hit + .38 * np.abs(vz-gravity*hit)/gravity
    angle = self.spin * np.minimum(t, stop)''')
    code=code.replace('vertices = centre[:, None, :] + rotated','''settle = np.clip((t-stop)*22.,0,1)
    rotated[:,:,2] *= 1.-.95*settle[:,None]
    vertices = centre[:, None, :] + rotated
    vertices[:,:,2] += np.maximum(.002-vertices[:,:,2].min(axis=1),0)[:,None]''')
    ns={'np':np}
    exec(compile(code,'tempered-ground','exec'),ns)
    for k,batch in enumerate(base.fragments):
        if not batch.source.name.startswith(('fleet.police.11.','fleet.police.12.')):continue
        n=shard_mesh(batch,75031+k)
        batch.apply=MethodType(ns['apply'],batch)
        print('FOUNDRY PANE',batch.fracture_frame,n,batch.source.name,flush=True)
    data=np.load(cache)
    rest=data['rest'];displace=data['displacement']
    ids=np.where((rest[:,2]>1.26)&(np.abs(rest[:,1]+.28)<.65))[0]
    if not len(ids):ids=np.argsort(rest[:,2])[-12:]
    track=displace[:,:,ids,2].astype('f').mean(2)
    lamps=[]
    for j in [11,12]:
        for item in cars[j].root.children_recursive:
            if 'lightbar-' in item.name:
                lamps.append((item,item.location.z,j-11))
    def position(i):
        for item,z,j in lamps:
            item.location.z=z+min(0.,float(track[max(0,min(i-6120,len(track)-1)),j]))
    return position

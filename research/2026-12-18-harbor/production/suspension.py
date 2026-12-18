"""Presentation-only hub compression on landing, using the evaluated wheel rest pose."""
from mathutils import Vector
import json,numpy as np
from guide import rotate
def sockets(car,row,j,frames,hz,track,folder,relative):
    data=np.load(folder/'physics/state.npz')['state'][frames*(120//hz),j]
    up=np.asarray([rotate(r)[2] for r in data])
    origin_z=data[:,2];target=Vector(row['centre'])
    wheel=min(car.wheels,key=lambda w:(relative(w)-target).length)
    amount=np.clip((frames/hz-row['time'])*240,0,1)
    for w in car.wheels:
        pivot=w.parent
        basis=(pivot.matrix_world @ pivot.matrix_basis.inverted()).to_3x3().inverted() @ car.root.matrix_world.to_3x3()
        motion=np.zeros((len(frames),3))
        if w==wheel: motion[:,0]=amount*row['travel']
        centre=np.asarray(relative(w))+motion
        # A tyre is a short cylinder. At 90 degrees only its half width is vertical.
        reach=.339*np.sqrt(np.maximum(1-up[:,0]**2,0))+.104*np.abs(up[:,0])
        z=origin_z+np.einsum('ij,ij->i',centre,up)
        need=np.maximum(0,reach-z-.008)*amount
        # Follow the strut travel when upright. Near 90 degrees the remaining
        # clearance is along the loaded sidewall and is limited separately.
        lift=np.minimum(need/np.maximum(.35,up[:,2]),.147)*np.clip((up[:,2]-.12)/.28,0,1)
        motion[:,2]+=lift
        sidewall=np.minimum(np.maximum(0,need-lift*up[:,2]),.041)
        motion+=up*sidewall[:,None]
        if __import__('os').getenv('PINCH'):
            from pathlib import Path
            cache=json.loads((Path(__file__).resolve().parents[1]/'evidence/pinch.json').read_text())
            slot=int(relative(w).x>0)*2+int(relative(w).y<0)
            for k,tick in enumerate(frames):
                contact=cache.get(str(int(tick*120/hz)))
                if contact and contact['vehicle']==j:
                    motion[k,2]=max(motion[k,2],contact['lift'][slot])
        track(pivot,'location',np.array(pivot.location)+motion @ np.array(basis).T,frames)
        print('CONTACT_HUB',row['id'],pivot.name,round(max(lift),5),round(max(sidewall),5),flush=True)

"""Attach front and rear safety-glass lines to their actual outward-facing triangles."""
import numpy as np

def attach(data):
    # Recover fixed material weights in the first undeformed exposure. Reuse for every frame.
    faces=data['laminated_vertices_world']
    lines=data['laminated_crack_segments_world']
    for j,offset in enumerate((4,0)):
        f=faces[:,j,offset:offset+4,:].astype(float)
        rest=faces[0,j].astype(float).reshape(2,4,3).mean(0)
        source=lines[0,j].copy().reshape(-1,3).astype(float)
        weights=[]
        for ix in [[0,1,3],[0,3,2]]:
            a,b,c=rest[ix]
            uv=(source-a) @ np.linalg.pinv(np.stack((b-a,c-a)))
            w=np.zeros((len(source),4));w[:,ix]=np.column_stack((1-uv.sum(1),uv))
            weights.append(w)
        w=np.where((weights[0].min(1)>=weights[1].min(1))[:,None],*weights)
        w=np.maximum(w,0.);w/=w.sum(1,keepdims=True)
        n=np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0])
        n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-8)
        q=w @ f+(.00072 if j==1 else -.00072)*n[:,None,:]
        lines[:,j]=q.reshape(lines[:,j].shape)

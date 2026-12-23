"""Residual support constraints. Work in vehicle coordinates, before projection.
Persistent inward yielding of right-side trim, reversible tire and roof compliance.
This contact refinement is one-way. It does not replace the rigid-body solver.
"""
import numpy as np
class Support:
    def __init__(self,body):
        self.inset=np.zeros(len(body.part),'f')
        self.rubber=np.isin(body.part,[i for i,n in enumerate(body.part_names) if n.startswith('wheel_')])
        self.audit=[]
        self.lamp=0.
    def resolve(self,m,r,xyz,t):
        assert t==len(self.audit)
        v=m['position_local']
        fixed=m["old_damage"]; old=v[fixed].copy()
        basis=r[2]
        def distance(x):
            return x@basis+xyz[2]
        z=distance(v);lo=z.min()
        if basis[0]<-.32:
            # Reveal the support plane to each vertex in local X. Once yielded,
            # the side cannot creep further without a new penetration.
            ix=(z<.0005)&(~self.rubber)&(v[:,0]>.54)&(~fixed)
            self.inset[ix]=np.maximum(self.inset[ix],(.0005-z[ix])/(-basis[0]))
        v[:,0]-=self.inset
        # Finite tire compliance and elastic clearance at the other supports.
        z=distance(v);q=(z<.0005)&(~fixed)
        v[q]+=(.0005-z[q,None])*basis
        assert not np.any(self.inset[fixed])
        assert np.array_equal(old,v[fixed])
        self.audit.append([t,float(lo),float(distance(v).min()),float(self.inset.max()),
                           int((self.inset>0).sum()),float(np.maximum(0,-z[self.rubber]).max())])
    def beacon(self,verts,r,xyz):
        # Collapse the mount along local Z. Keep the bottom flush with the roof.
        z=verts[:,:3]@r[2]+xyz[2]
        if r[2,2]<-.2:
            self.lamp=max(self.lamp,min(.13,float((.0005-z.min())/(-r[2,2]))))
        verts[:,2]-=self.lamp
        z=verts[:,:3]@r[2]+xyz[2]
        self.audit[-1].extend([float(self.lamp),float(z.min())])

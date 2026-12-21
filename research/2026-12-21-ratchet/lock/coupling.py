"""Complement the lattice audit with the separate late door and roof terms in camera.vert."""
from pathlib import Path
from vertex_audit import smooth,band
import numpy as np,json
D=Path(__file__).resolve().parent
q=D.parents[2]/'.runtime/rivet'
a=np.load(q/'taurus/all.npz')['mesh']
p=a[:,:3]
m=(a[:,6]<.1)&(p[:,0]<-.08)&(p[:,1]>-2.05)&(p[:,1]<1.35)&(p[:,2]>-.55)&(p[:,2]<.58)&np.isin(a[:,8],(0,1))&(a[:,12:14].max(1)<.02)
v=a[m]
x,y,z=v[:,:3].T
w=smooth(-.72,.72,x)[:,None]
follow=1.-.14*v[:,15]
r=v[:,12]*(.94+.06*np.cos(y*7.4+x*2.7))*follow
u=v[:,13]*(.62+.38*smooth(.08,.72,z))*follow
h=-band(y,-1.64,-1.31,.65,.96)*(z-.29)*(.12+.88*np.maximum(v[:,12],.84*v[:,13]))
st=np.load(q/'structure.npz')['state']
assert not st[81].any()
# Disabling only the sill in a first shader left this extra hinge term active.
values=[]
for i in range(81,480):
 response=st[i,0]*(1.-w)+st[i,1]*w
 rail=r*response[:,0]
 pillar=u*response[:,1]
 hinge=h*response[:,3]
 residual=np.sqrt((.18*rail+.13*pillar)**2+hinge**2+(rail+pillar)**2)
 values.append([i,float(residual.max()),float(np.abs(hinge).max()),int((residual>.001).sum())])
print(len(x),np.max(values,axis=0))
np.savetxt(D/'coupling.tsv',values,fmt=['%d','%.8f','%.8f','%d'],delimiter='\t',header='frame\tresidual_m\thinge_max_m\tvertices_above_1mm',comments='')

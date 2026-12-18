"""One-way guide on the underside of moving sills. Both clevis positions are fixed."""
import numpy as np

def rotate(row):
    a,p,r=row[3:6].astype('d')
    c,d,e=np.cos([a,p,r]);s,t,u=np.sin([a,p,r])
    return np.array([[c,-s,0],[s,c,0],[0,0,1]])@np.array([[1,0,0],[0,d,-t],[0,t,d]])@np.array([[e,0,u],[0,1,0],[-u,0,e]])

def solve(span,rows,origin):
    xyz=np.asarray(span,dtype='d')+np.asarray(origin)
    raw=xyz.copy()
    def smooth(x):
        v=np.clip(x,0,1)
        return v*v*(3-2*v)
    t=np.minimum(np.linalg.norm(xyz-xyz[0],axis=1),np.linalg.norm(xyz-xyz[-1],axis=1))
    for row in rows[3:]:
        if np.linalg.norm(row[:3]-xyz[-1])>16:continue
        m=rotate(row)
        if m[2,2]<.63:continue
        off=(xyz-row[:3])@m
        # Account for the curved cable between control points and its 39 mm radius.
        near=smooth((1.58-np.abs(off[:,0]))/.44)*smooth((3.02-np.abs(off[:,1]))/.44)
        travel=np.maximum(0,off[:,2]-.344)*near*smooth(t/.49)
        xyz[:,2]=np.maximum(.045,xyz[:,2]-travel/m[2,2])
    xyz[[0,-1]]=raw[[0,-1]]
    if __import__('os').getenv('PINCH') and np.linalg.norm(raw[0]-rows[1,:3])<3.41:
        from pinch import bend
        # Only the blue line. Verify its fixed hitch, including the transform.
        anchor=rows[1,:3]+rotate(rows[1])@np.array([.67,-2.88,.55])
        if np.linalg.norm(raw[0]-anchor)<.05:xyz=bend(xyz,rows)
    return xyz-np.asarray(origin)

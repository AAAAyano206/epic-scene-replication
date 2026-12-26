"""Choose the nearest clear heading on a measured ground plane. Same six aspects."""
from grounding import *
from probe import probe
def shift(n,deg):
    v=np.deg2rad(deg);a,b,c=n
    M=np.array([[0,-c,b],[c,0,-a],[-b,a,0]])
    return np.eye(3)+np.sin(v)*M+(1-np.cos(v))*M@M
class Search:
    def __init__(self,street,source,balanced=False):
        self.balanced=balanced
        gs=np.load(source);self.points={k:gs[k] for k in ['xyz','opacity','color']}
        self.frames={i:dict(np.load(street/f'{i:02}.npz'))for i in STATIONS}
    def __call__(self,c,street,q,V,K,g,i):
        n,h=road(g,i);M=V.cpu().numpy()
        yy,xx=np.mgrid[:600,:800]
        z=q['depth']
        ray=np.stack([xx+.5,yy+.5,np.ones_like(xx)],-1)@np.linalg.inv(q['K']).T
        floor=h-(ray@n)*z
        # Conservative obstacle band. Exclude asphalt, highly transparent rays
        # and surfaces well behind the whole vehicle. No semantic masks.
        valid=(floor>.23)&(floor<2.6)&(z>2.)&(z<13.)&(q['alpha']>.62)
        hit=(ray*z[...,None])[valid]
        results=[];choices=[]
        for angle in [0,-2,2,-4,4,-6,6,-8,8,-10,10,-12,12,-14,14]:
            v=M.copy();v[:3]=shift(n,angle)@M[:3]
            p=(hit-v[:3,3])@v[:3,:3]
            outside=np.maximum(abs(p[:,[0,2]])-np.array([1.09,2.55]),0.)
            dis=np.linalg.norm(outside,axis=1)
            close=int((dis<.6).sum())
            # Rasterize again for each candidate: screen separation and depth.
            _,m,d=draw(c,gpu(v),K,c[4].sigmoid())
            m=m[...,0]>.5;y1,x1=np.where(m)
            border=min(x1.min(),799-x1.max(),599-y1.max())
            dh=(z+.35<d)&m
            occupied=valid&(z<v[2,3]+2.45)
            dil=cv.dilate(occupied.astype('uint8'),cv.getStructuringElement(cv.MORPH_ELLIPSE,(65,33)))
            conflict=float(dh.sum()/m.sum())
            crowd=float(dil[m].mean())
            penalty=1.*conflict+3*crowd+min(close,40000)*.000002+.00060*abs(angle)
            if border<22:penalty+=10
            if self.balanced:
                penalty+=.0125*angle**2+max(0,60-border)*.01
            choices.append(v)
            results.append(dict(deg=angle,depth_fraction=conflict,crowding=crowd,points_within_60cm=close,
                                border=int(border),cost=float(penalty)))
        j=int(np.argmin([r['cost'] for r in results]))
        v=choices[j];origin=v[:3,3]+.73*v[:3,1]
        env,seen=probe(self.points,self.frames,i,origin)
        assert np.allclose(-v[:3,1],n,atol=1e-5)
        return gpu(v),env,dict(tested=results,selected=j,observed=float(seen.mean()),center=origin.tolist())
if __name__=='__main__':
    name=sys.argv[1];bal=len(sys.argv)>3
    run2(Path('out/center' if bal else 'out/clear'),Search(Path('out')/name,sys.argv[2],bal),[name])

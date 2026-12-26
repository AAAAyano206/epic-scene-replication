"""Use the inverse model as a relative transport term and keep contact light."""
from base import *
from groundlight import solve

def apply(field,alpha,gain):
    return srgb(linear((field/alpha.clamp_min(.001)).clamp(0,1))*gain)*alpha
def render(street):
    start=time.time()
    road,xyz,op,g,c,obs,dirs,v,n,p,labels=setup(street)
    shots=[]
    for test,j,i,a,q,V,K,vis,w,h in cameras(g,road,xyz,op,street):
        if test:continue
        f=cache(street,False,j)
        load=lambda path:t.load(path,map_location='cuda',weights_only=True)
        raw,m,d,parts=load(f); full=load(f.with_suffix('.full'))
        recover,relit,coverage=load(f.with_suffix('.inv'))
        bg=cv.imread(str(HOME/'plates'/street/('%02d.png'%i)))[:,:,::-1]/255.
        mm=m.cpu().numpy()
        sky,gain,stats=solve(xyz,op,V.cpu().numpy(),K.cpu().numpy(),bg,mm[...,0],parts.argmax(-1).cpu().numpy(),d.cpu().numpy(),q['depth'])
        # Use the larger of the inferred extinctions to avoid double-counting.
        shadow=np.minimum(vis**.79,sky**.64)
        # Transfer in linear space, preserving photographic colour on unobserved rays.
        paint=parts[...,1:2];glass=parts[...,2:3]
        change=(linear((relit/m.clamp_min(.01)).clamp(0,1))-linear((recover/m.clamp_min(.01)).clamp(0,1)))
        x=linear((full/m.clamp_min(.01)).clamp(0,1))
        limit=.013+x*.3
        adj=limit*t.tanh(change/limit)*(paint+glass).clamp(0,1)
        lighting=gpu((1/gain).clip(.23,1.1)**.68)
        relit_car=srgb((x+adj)*lighting)*m
        no_swap=srgb(x*lighting)*m
        for key,col in [('neutral',no_swap),('joint',relit_car)]:
            store({},key+street,j,False,col,m,parts,shadow,bg)
        s=stat(i,a,mm,d.cpu().numpy(),shadow,q)
        s.update(mask_id=fp(mm[...,0]>.5),exposure=lighting.tolist(),effect=float(85*(relit_car-no_swap).abs().sum()/m.sum()))
        shots.append(s)
    write(street,'joint',start,{},shots,{})
if __name__=='__main__':render(sys.argv[1])

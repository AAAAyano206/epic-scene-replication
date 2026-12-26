"""Separate road occlusion and radiometric matching from the held vehicle field."""
from base import *
from groundlight import solve

def run(street):
    start=time.time()
    road,xyz,op,g,c,obs,dirs,v,n,p,labels=setup(street)
    result={};shots=[]
    for test,j,i,a,q,V,K,vis,w,h in cameras(g,road,xyz,op,street):
        if test:continue
        raw,m,d,parts=t.load(cache(street,test,j),map_location='cuda',weights_only=True)
        bg=cv.imread(str(HOME/'plates'/street/('%02d.png'%i)))[:,:,::-1]/255.
        mm=m.cpu().numpy()
        shadow,gain,stats=solve(xyz,op,V.cpu().numpy(),K.cpu().numpy(),bg,mm[...,0],parts.argmax(-1).cpu().numpy(),d.cpu().numpy(),q['depth'])
        assert np.isfinite(shadow).all() and (shadow>=0).all()
        # solve returns gain towards a neutral card; for placement use its inverse.
        exposure=np.clip(1/gain,.24,1.33)
        corrected=srgb(linear((raw/m.clamp_min(.001)).clamp(0,1))*gpu(exposure))*m
        for key,col in [('floor',raw),('meter',corrected)]:
            store(result,key+street,j,False,col,m,parts,shadow,bg)
        s=stat(i,a,mm,d.cpu().numpy(),shadow,q)
        s.update(mask_id=fp(mm[...,0]>.5),meter=stats,inverse_gain=exposure.tolist(),
            visibility_change=float(np.abs(shadow-vis).mean()),body_change=float((corrected-raw).abs().sum()*85/m.sum()))
        shots.append(s)
        np.savez_compressed(cache(street,test,j).with_suffix('.npz'),shadow=shadow,exposure=exposure)
    write(street,'ground',start,result,shots,{})
if __name__=='__main__':run(sys.argv[1])

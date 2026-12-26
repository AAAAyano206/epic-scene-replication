"""Relight observed surface points, no use of target car RGB under novel lighting."""
from base import *
import factor
def light(road,i,V,r,flip):
    env=np.load(road/'multi'/('%02d.npz'%i))['env'].astype('float32')
    # Measure solid-angle mean. The maps are camera-oriented, not car-oriented.
    weight=np.sin(np.pi*(np.arange(len(env))+.5)/len(env))
    mean=np.average((env**2.2).mean((1,2)),weights=weight)
    u=r@V[:3,:3].T
    if flip:u=u*gpu([-1,1,-1])
    return incident(env,u)*(.18/max(1e-5,mean))
def run(street):
    start=time.time()
    road,xyz,op,g,c,obs,dirs,v,n,p,labels=setup(street)
    ids=t.where(((p==1)|(p==2))&(v.sum(1)>=6))[0]
    net,trace=factor.fit(linear(obs[ids]),dirs[ids],v[ids],n[ids],p[ids],c[0][ids])
    trace['surface_points']=len(ids)
    result={};shots=[]
    with t.no_grad():
        for test,j,i,a,q,V,K,vis,w,h in cameras(g,road,xyz,op,street):
            raw,m,d,parts=t.load(cache(street,test,j),map_location='cuda',weights_only=True)
            body,spec,r,gain=net.components(t.arange(len(ids),device='cuda'),directions(c[0][ids],V))
            old=body+spec
            modes={'recover':old}
            if not test:
                new=light(road,i,V,r,False);turn=light(road,i,V,r,True)
                modes.update(body=body,source=spec,relit=body+gain*new,rotated=body+gain*turn)
            # Rasterize each term with the same opacity and the same occluders.
            data=t.zeros((len(p),3*len(modes)+1),device='cuda')
            data[ids,:-1]=t.cat([srgb(value)for value in modes.values()],-1)
            data[ids,-1]=1.
            z,_=raster(*c[:4],data,V,K,w,h)
            cover=z[...,-1:];support=cover/m.clamp_min(.001)
            base=raw*(1-support).clamp(0,1)
            out={k:z[...,3*l:3*l+3]+base for l,k in enumerate(modes)}
            bg=None if test else road_image(street,i)
            for key,colour in out.items():
                if key=='source':colour=z[...,6:9]
                if key in ['body','source']:
                    store(result,key+street,j,False,colour,m,parts,vis,np.zeros_like(bg))
                else:store(result,key+street,j,test,colour,m,parts,vis,bg)
            if not test:
                s=stat(i,a,m.cpu().numpy(),d.cpu().numpy(),vis,q)
                s.update(mask_id=fp(m[...,0].cpu().numpy()>.5),coverage=float(cover.sum()/m.sum()),
                    source_mean=float(spec.mean()),new_mean=float((gain*new).mean()),
                    old_to_new=float(85*(out['recover']-out['relit']).abs().sum()/m.sum()),
                    turn_effect=float(85*(out['relit']-out['rotated']).abs().sum()/m.sum()))
                shots.append(s)
                t.save([out['recover'].cpu(),out['relit'].cpu(),support.cpu()],cache(street,False,j).with_suffix('.inv'))
    write(street,'inverse',start,result,shots,trace)
if __name__=='__main__':run(sys.argv[1])

"""S0 vs polarized Fresnel transport on the same car, controlled probe substitutions."""
from synthesis import *
from polar import reflect_map

def run(street,scene_id):
    road=ROOT/'out'/street;start=time.time()
    xyz,op,g,c=scene(CAR,road)
    obs,dirs,valid,err,n,part=t.load('out/data.pt',weights_only=True)
    labels=F.one_hot(part,6).float()
    bundle=load_textures(c,False)
    make,gate,trace=fit(c,part,labels,bundle,obs,dirs,valid,n)
    env=gpu(np.load('raw/env'+str(scene_id)+'.npy'))
    lut=gpu(json.load(open('raw/ridge.json'))['factor'])
    # Fixed car-local light frame across all six views. Positive camera Y is down.
    axis=gpu([1,-1,1]);A=env.permute(2,3,0,1).reshape(1,12,256,512)
    A=F.pad(A,(2,2,0,0),mode='circular');A=F.pad(A,(0,0,2,2),mode='replicate')
    env=F.avg_pool2d(A,5,1)[0].permute(1,2,0).reshape(256,512,3,4)
    tags=['s0','stokes'];dests=[Path('out')/(k+'p'+str(scene_id)+street) for k in tags]
    for folder in dests:folder.mkdir(exist_ok=True)
    shots=[]
    with t.no_grad():
        for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
            q,V,K,vis=frame(i,a,g,road,xyz,op)
            buf=make(V,K,800,600);raw,m,d,parts=buf
            y,x=t.where((parts[:,:,1]>.95)&(m[...,0]>.88))
            prior=raw.clone()
            for sy,sx in zip(y.split(16384),x.split(16384)):
                v=sample(bundle,V,K,buf,(sy,sx));pred,_=gate(*v)
                prior[sy,sx]=pred*m[sy,sx]
            nv=directions(c[0],V)
            normal=t.where((nv*n).sum(1,keepdim=True)<0,-n,n)
            fields,_=raster(*c[:4],normal,V,K,800,600)
            fields=F.avg_pool2d(fields.permute(2,0,1)[None],7,1,3)[0].permute(1,2,0)
            N=unit(fields[y,x])*axis
            ij=t.stack([x+.5,y+.5,t.ones_like(x)],1)
            ray=unit(-(ij@t.linalg.inv(K).T)@V[:3,:3])*axis
            N=t.where((N*ray).sum(1,keepdim=True)<0,-N,N)
            rgb,pol=reflect_map(env,N,ray,1.52)
            cosine=(N*ray).sum(-1).clamp(0,1)
            ridge=lut[(cosine.acos()*180/np.pi).long().clamp(0,89)].clamp(.4,2.2)[:,None]
            base=linear((prior[y,x]/m[y,x]).clamp(0,1))
            images=[];normalization=rgb.mean(0,keepdim=True)
            for folder,ref in zip(dests,[rgb,pol]):
                # Bounded differential experiment. R70 still contains baked light.
                change=(ref-normalization)*ridge
                out=prior.clone()
                out[y,x]=srgb((base+.065*t.tanh(change*3)).clamp_min(0))*m[y,x]
                assert t.isfinite(out).all()
                images.append(out)
                savepng(folder/('%02d.png'%j),blend(road_image(street,i),out.cpu().numpy(),m.cpu().numpy(),vis))
            diff=(images[1][y,x]-images[0][y,x]).abs().mean(1)*255
            shots.append(dict(angle=a,station=i,paint=int(len(x)),mae=float(diff.mean()),
                p95=float(t.quantile(diff,.95)),change_over_one=int((diff>1).sum()),mask_id=fp(m.cpu().numpy()>.5)))
        for folder,k in zip(dests,tags):
            (folder/'scores.json').write_text(json.dumps(dict(probe=int(scene_id),mode=k,street=street,shots=shots,seconds=time.time()-start),indent=1,allow_nan=False)+'\n')
    print(street,scene_id,np.mean([s['mae']for s in shots]))
if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]))

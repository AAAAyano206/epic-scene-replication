"""Road-level experiment. Wheel support in metres; relative exposure from road RGB-D."""
from confidence import *
from fuse import AXES,ORIGIN
def zones(x,op):
    regions=[];u,y,z=x.T
    for i in [-1,1]:
        for j in [-1,1]:
            mask=(u*i>.6)&(y<.32)&(op>.55)&(abs(z-1.36*j)<.32)
            b=np.percentile(y[mask],5);lo=mask&(y<np.percentile(y[mask],10))
            regions.append((int(i),int(j),float(b),float(np.median(z[lo])),int(mask.sum())))
    return regions
def support(c):
    # Register the observed outer surface to the receiver, no hidden parts added.
    x=c[0].cpu().numpy().copy();op=c[3].cpu().numpy().copy();ms=zones(x,op)
    for i,j,b,z,count in ms:
        # Continuous shift across a 0.75 m wheel volume, with a 0.12 m taper.
        rad=np.hypot(x[:,2]-z,x[:,1]-.32)
        weight=np.clip((.495-rad)/.12,0.,1.)*np.clip((x[:,0]*i-.51)/.11,0,1)
        weight=weight**2*(3.-2.*weight)
        x[:,1]-=weight*b
    near=x[:,1]<0
    x[near,1]=0.
    out=[gpu(x)]+list(c[1:])
    return out,dict(before=ms,after=zones(x,op),below_plane_centers=int(near.sum()))
def source_road():
    data=np.load('car/scan.npz');K=data['K'];z=data['z']*.001
    y,x=np.mgrid[:192,:256];grid=np.stack([x+.5,y+.5,np.ones_like(x)],-1)
    frames=[]
    for i in np.load('cache/pts.npz')['train']:
        P=data['pose'][i];k=K[i].copy();k[:2]*=256/960
        p=((grid@np.linalg.inv(k).T)*z[i,:,:,None])@P[:3,:3].T+P[:3,3]
        u,h,f=((p-ORIGIN)@AXES.T).transpose(2,0,1)
        ok=(abs(h)<.055)&((abs(u)>1.22)|(abs(f)>2.75))&(z[i]>.6)&(z[i]<5.5)
        if ok.sum()<100:continue
        im=cv.resize(cv.imread(f'car/{i:03}.jpg'),(256,192),interpolation=cv.INTER_AREA)
        frames.append(np.median(im[ok,::-1],0))
    return np.median(frames,0)/255
def target_road(q,n,h):
    y,x=np.mgrid[:600,:800]
    ray=np.stack([x+.5,y+.5,np.ones_like(x)],-1)@np.linalg.inv(q['K']).T
    z=q['depth'];floor=(ray@n)*z
    ok=(abs(floor-h)<.22)&(q['alpha']>.7)&(z>4.)&(z<14.)&(abs(x-400)<264)
    return np.median(q['rgb'][ok],axis=0),int(ok.sum())
def pavement_ratio(src,trg):
    # Exposure only; asphalt reflectances differ. Use a bounded partial estimate.
    w=np.array([.213,.715,.072])
    r=(trg@w)/(src@w)
    return float(np.clip(r**.44,.70,1.08))
@t.no_grad()
def run2(out,placement=None,roads=('arc','lane')):
    start=time.time()
    gate=model();gate.load_state_dict(t.load('out/gate/confidence.pt',weights_only=True));gate.eval()
    c,b,q=bundle(Path('cache'),Path('out/dense'))
    adjusted,stats=support(c);print(stats,flush=True)
    src=source_road();stats['source_road']=src.tolist()
    out.mkdir(exist_ok=True,parents=True)
    (out/'wheel.json').write_text(json.dumps(stats,indent=1)+'\n')
    fit=t.load('out/fit-dense/light.pt',weights_only=True);light=net()
    light.load_state_dict(fit['state']);n=fit['normal'];wc=classify(c[0],c[4])
    lut=gpu(np.load('response.npz')['neural'])
    xyz=adjusted[0].cpu().numpy();op=c[3].cpu().numpy()
    for roadname in roads:
        street=Path('out')/roadname;g=np.load(street/'ground.npz')
        data={'support':[],'exposure':[]}
        for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
            q,V,K,vis=frame(i,a,g,street,xyz,op)
            target,num=target_road(q,*road(g,i));ratio=pavement_ratio(src,target)
            env=np.load(street/'multi'/f'{i:02}.npz')['env']
            audit={}
            if placement:
                V,env,audit=placement(adjusted,street,q,V,K,g,i)
            col,base=change(adjusted,n,wc,V,env,light,lut)
            lit,m0,dep=draw(adjusted,V,K,col);flat=draw(adjusted,V,K,base)[0]
            gain=cv.GaussianBlur(lit+.02,(0,0),2.5)/cv.GaussianBlur(flat+.02,(0,0),2.5)
            # Shade in the capture frame, including the original wheel position.
            # Transfer the resulting attributes via the same Gaussian IDs.
            x,fields,m,d=options(c,b,V,K,800,600)
            pred,w=sample(gate,x,fields)
            paint=(.55*fields[:,:,2]+.45*pred).clamp(0,1)
            # Recover source UV per displaced surface pixel with a splatted
            # inverse correspondence, not a newly drawn wheel or replacement mask.
            uvw=(c[0]@V[:3,:3].T+V[:3,3])@K.T
            uv0=uvw[:,:2]/uvw[:,2:]
            now=(adjusted[0]@V[:3,:3].T+V[:3,3])@K.T
            shift=uv0-now[:,:2]/now[:,2:]
            delta=raster(*adjusted[:4],F.pad(shift,(0,1)),V,K,800,600)[0][...,:2]
            py,px=t.meshgrid(t.arange(600,device='cuda'),t.arange(800,device='cuda'),indexing='ij')
            uv=(t.stack([px,py],-1)+.5+delta/gpu(m0).clamp_min(.04))/gpu([400,300])-1
            rgb=F.grid_sample(paint.permute(2,0,1)[None],uv[None],align_corners=False)[0].permute(1,2,0).cpu().numpy()
            rgb*=np.clip(gain,.86,1.14)
            vis=receiver(xyz,op,V.cpu().numpy(),K.cpu().numpy(),600,800)
            m0=m0*m0/(m0*m0+(1-m0)**2)
            row=stat(i,a,m0,dep,vis,q)
            row.update(audit)
            row.update(target_road=target.tolist(),road_pixels=num,elapsed=time.time()-start)
            for tag,mul in ([('exposure',ratio)] if placement else [('support',1.),('exposure',ratio)]):
                dst=out/(roadname+'-'+tag);dst.mkdir(exist_ok=True,parents=True)
                savepng(dst/f'{j:02}.png',blend(q['rgb'],rgb*m0*mul,m0,vis))
                data[tag].append(dict(row,exposure=mul))
            print(roadname,j,ratio,num,flush=True)
        for tag,rows in data.items():
            if not rows:continue
            (out/(roadname+'-'+tag)/'report.json').write_text(json.dumps(dict(frames=rows,elapsed=time.time()-start),indent=1)+'\n')
if __name__=='__main__':run2(Path(sys.argv[1]))

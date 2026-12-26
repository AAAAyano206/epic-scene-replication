"""Restore details with an edge-aware 4-neighbour camera field, no screen painting."""
from base import *
from coherent import choose
def render(bundle,V,K,buf,option):
    raw,m,d,parts=buf
    depth=smooth_depth(smooth_depth(d,m,parts),m,parts)
    data=(raw,m,depth,parts)
    sy,sx=t.where((m[...,0]>.74)&(parts.amax(-1)>.84))
    batches=[sample(bundle,V,K,data,(y,x)) for y,x in zip(sy.split(8192),sx.split(8192))]
    feat,col,cost,good,prior=[t.cat(a) for a in zip(*batches)]
    target,confidence=choose(feat,col,cost,good,prior,parts[sy,sx],t.stack([sx,sy],1))
    region=parts[sy,sx].argmax(-1)
    scale=gpu([.20,.78,.68,.9,.68,.6])[region,None]
    if option=='trim':scale*=((region==3)|(region==4)|(region==5))[:,None]
    out=raw.clone();out[sy,sx]=t.lerp(prior,target,scale)*m[sy,sx]
    assert t.isfinite(out).all()
    return out,dict(accepted=float((confidence>.37).float().mean()),mean=float(confidence.mean()))
def run(street,option):
    start=time.time()
    road,xyz,op,g,c,obs,dirs,v,n,p,labels=setup(street)
    bundle=load_textures(c,False)
    result={};shots=[]
    with t.no_grad():
        for test,j,i,a,q,V,K,vis,w,h in cameras(g,road,xyz,op,street):
            raw,m,d,parts=t.load(cache(street,test,j),map_location='cuda',weights_only=True)
            out,stats=render(bundle,V,K,(raw,m,d,parts),option)
            bg=None
            if not test:
                bg=cv.imread(str(HOME/'plates'/street/('%02d.png'%i)))[:,:,::-1]/255.
                shot=stat(i,a,m.cpu().numpy(),d.cpu().numpy(),vis,q)
                shot.update(mask_id=fp(m[...,0].cpu().numpy()>.5),rays=stats)
                shots.append(shot)
                t.save(out.cpu(),cache(street,test,j).with_suffix('.'+option))
            store(result,option+street,j,test,out,m,parts,vis,bg)
    write(street,option,start,result,shots,{})
if __name__=='__main__':run(*sys.argv[1:3])

"""Train-only distant environment. No target-view photograph enters the atlas or mask."""
import torch as t
import torch.nn.functional as F

@t.no_grad()
def environment(images,K,T):
    device=K.device
    y,x=t.meshgrid(t.arange(600,device=device),t.arange(800,device=device),indexing='ij')
    local=t.stack([(x-K[0,2])/K[0,0],(y-K[1,2])/K[1,1],t.ones_like(y)],-1)
    def rays(i):
        a=local@T[i,:3,:3]
        yaw=t.atan2(a[...,0],a[...,2])
        pitch=t.asin(F.normalize(a,dim=-1)[...,1].clamp(-1.,1.))
        return t.stack([yaw/1.8,pitch/.83],-1)
    size=(896,2048)
    grids=[rays(i)for i in range(len(T))]
    atlas=t.zeros((*size,4),device=device);masks={}
    for i,im in images.items():
        r,g,b=im.unbind(-1)
        # High blue or nearly white pixels connected locally to sky. Exclude dark architecture.
        m=(y<350)&(b>.56)&(g>.43)&(b+0.005>g)&(((b-r)>.095)|((r>.77)&(b>.85)))
        cloud=F.avg_pool2d(m.float()[None,None],9,1,4,count_include_pad=False)[0,0]>.90
        keep=m&cloud;masks[i]=keep
        c=(grids[i][keep]+1)*im.new_tensor([size[1]-1,size[0]-1])*.5
        ix,iy=c.round().long().unbind(-1)
        atlas.view(-1,4).index_add_(0,iy.clamp(0,size[0]-1)*size[1]+ix.clamp(0,size[1]-1),F.pad(im[keep],(0,1),value=1.))
    source=atlas.permute(2,0,1)[None]
    assert int(source[:,3].sum())>500
    mean=source[:,:3].sum((2,3),keepdim=True)/source[:,3:].sum()
    pano=mean.expand(-1,-1,*size).clone()
    for k in (64,16,4,1):
        tile=F.avg_pool2d(source,k,k)
        tile=F.avg_pool2d(tile,3,1,1,count_include_pad=False)
        tile=F.interpolate(tile,size=size,mode='bilinear',align_corners=False)
        pano=t.where(tile[:,3:]>1e-4,tile[:,:3]/tile[:,3:].clamp_min(1e-4),pano)
    # Below the horizon or outside observed sky, retain the original background.
    avg=t.stack([im[:75].mean((0,1))for im in images.values()]).mean(0)
    distant=[]
    for grid in grids:
        sky=F.grid_sample(pano,grid[None],align_corners=True,padding_mode='border')[0].permute(1,2,0)
        blend=((360-y)/40.).clamp(0.,1.)[...,None]
        distant.append(t.lerp(avg.expand_as(sky),sky,blend))
    return distant,masks,pano

"""Check projected body location against the depth rendered by each camera.
A ray inside the sedan envelope is only a proxy. It does not classify the pixel.
"""
from printlab import D,Q,S,cv,np,c,json
from fragments import basis
from pathlib import Path
from itertools import product
root=D/'solve'
frames={'rushes':range(6120,7680),'groundside':range(7020,7620),'witness':range(6720,7680,5),'square':range(6720,7020)}
box=np.array(list(product([-.95,.95],[-2.48,2.48],[0.,1.52])))
def geometry(i,a,mat,lens,depth):
    rot=basis(a)
    rel=a[:3]-mat[:3,3]
    cam=(box @ rot.T+rel) @ mat[:3,:3]
    d=-cam[:,2]
    if d.max()<.1:return [0,0,False]
    f=lens*1344/36
    xy=cam[:,:2]*[f,-f]/np.maximum(.1,d[:,None])+[672,294]
    lo=xy.min(0);hi=xy.max(0)
    on_screen=bool((lo>=0).all() and (hi<[1344,588]).all() and d.min()>.1)
    x,y=np.clip(np.floor(lo),0,[1344,588]).astype(int)
    w,h=np.clip(np.ceil(hi),0,[1344,588]).astype(int)
    if w<=x or h<=y:return [0,0,False]
    # Sample a fixed three-pixel grid in image coordinates in every frame.
    yy,xx=np.mgrid[y:h:3,x:w:3]
    v=depth[yy,xx]*(650./65535.)
    mask=(v>d.min()-.05)&(v<d.max()+.05)
    z=v[mask]
    xyz=np.column_stack(((xx[mask]-671.5)*z/f,(293.5-yy[mask])*z/f,-z))
    u,l,t=((xyz @ mat[:3,:3].T-rel) @ rot).T
    above=(xyz @ mat[2,:3]+mat[2,3])>.085
    inside=(abs(u)<1.01)&(abs(l)<2.55)&(t>-.13)&(t<1.62)&above
    return [int(inside.sum()),int(xx.size),on_screen]
def run():
    st=np.load(root/'state.npz')['state']
    prev=np.load(D.parent/'2026-12-18-grit/solve/physics/state.npz')
    assert np.array_equal(prev['state'][:,:11],st[:,:11])
    assert np.array_equal(prev['state'][:,11:,:2],st[:,11:,:2])
    for k in ['tension','rope_distance','rope_slack']:
        assert np.array_equal(prev[k],np.load(root/'state.npz')[k])
    summary={}
    for tag,span in frames.items():
        camera=S/'solve/camera.npz' if tag=='rushes' else Q/(('witness' if tag=='square' else tag)+'.npz')
        data=np.load(camera);world=data['world'];lens=data['lens']
        readings=[]
        for f in span:
            if f<6720:continue
            depth=cv.imread(str(Q/tag/f'depth/z{f}.png'),-1)
            assert depth is not None,(tag,f)
            readings.append([f,*[geometry(f,st[f,j],world[f-6120],lens[f-6120],depth)for j in (11,12)]])
        obj={}
        for j,lo,hi in [(1,6784,7060),(2,7064,7560)]:
            subset=[(f,r[j])for r in readings for f in [r[0]] if lo<=f<hi]
            if not subset:continue
            obj['police'+str(j+7)]={'sampled':len(subset),'body_box_inside':sum(b[2] for _,b in subset),
                'minimum_depth_samples':min(b[0] for _,b in subset),'below_10_rays':[i for i,b in subset if b[0]<10]}
        summary[tag]=dict(camera=c.sha(camera),views=obj,frames=readings)
        print(tag,{k:(v['sampled'],v['body_box_inside'],v['minimum_depth_samples'],len(v['below_10_rays']))for k,v in obj.items()},flush=True)
    (D/'evidence/sightlines.json').write_text(json.dumps(summary,separators=(',',':'))+'\n')
if __name__=='__main__':run()

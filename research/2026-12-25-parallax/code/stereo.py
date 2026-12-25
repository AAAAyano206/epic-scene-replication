"""Evaluate real multi-view correspondences against the prior. Never densify absent features."""
from pathlib import Path
import numpy as np, sys, json, itertools, cv2, OpenEXR
D=Path(__file__).resolve().parents[1]
buffers=Path(sys.argv[1]);images=Path(sys.argv[2])
data=json.loads((D/'cameras.json').read_text())
views={}; sift=cv2.SIFT_create(contrastThreshold=.018,edgeThreshold=11)
seq=[0,1,2,7,8,11]
for j,i in enumerate(seq,1):
    cam=data['fit'][str(i)]
    t=np.array(cam['cam_to_world'])
    with OpenEXR.File(str(buffers/'out'/f'pxcal{j}'/f'Position-{j:04}.exr'),separate_channels=True) as a:
        pos=np.stack([a.channels()[k].pixels.copy() for k in 'XYZ'],axis=2)
    with OpenEXR.File(str(buffers/'out'/f'pxcal{j}'/f'IndexMA-{j:04}.exr'),separate_channels=True) as a:
        mask=(a.channels()['R'].pixels.copy()>0).astype(np.uint8)
    raw=cv2.imread(str(images/f'{i:02}.jpg'),0)
    mask[:52]=0
    features,desc=sift.detectAndCompute(raw,cv2.resize(mask,raw.shape[::-1],interpolation=cv2.INTER_NEAREST))
    uv=(np.array([p.pt for p in features])+.5)*[560/raw.shape[1],375/raw.shape[0]]
    f=cam['camera'][-1]
    rays=np.column_stack([uv[:,0]-280,187.5-uv[:,1],np.full(len(uv),-f)])@t[:,:3].T
    rays/=np.linalg.norm(rays,axis=1,keepdims=True)
    views[i]=dict(desc=desc,uv=uv,rays=rays,P=pos[uv[:,1].astype(int),uv[:,0].astype(int)],C=t[:,3],f=f)
def pairs(d,e):
    nearest=cv2.BFMatcher().knnMatch(d,e,k=2)
    return {(a.queryIdx,a.trainIdx) for a,b in nearest if a.distance<.78*b.distance}
links=set();records=[]
for i,k in itertools.combinations(seq,2):
    A=views[i];B=views[k]
    if np.dot(A['C'][:2],B['C'][:2])<-.5*np.linalg.norm(A['C'][:2])*np.linalg.norm(B['C'][:2]):continue
    good=pairs(A['desc'],B['desc'])&{(n,m) for m,n in pairs(B['desc'],A['desc'])}
    pts=[]
    for m,n in sorted(good):
        a=A['rays'][m];b=B['rays'][n]
        if abs(np.dot(a,b))>.965:continue
        d,e=np.linalg.lstsq(np.stack([a,-b],axis=1),B['C']-A['C'],rcond=None)[0]
        if min(d,e)<.4:continue
        p=A['C']+d*a;q=B['C']+e*b;v=(p+q)*.5
        gap=np.linalg.norm(p-q);near=max(np.linalg.norm(v-A['P'][m]),np.linalg.norm(v-B['P'][n]))
        if gap>.04 or near>.12:continue
        links.add(((i,m),(k,n)))
        pts.append(dict(ids=[m,n],xyz_m=v.round(4).tolist(),gap_mm=round(1000*gap,2),prior_distance_mm=round(1000*near,2)))
    records.append(dict(frames=[i,k],mutual=len(good),survived=len(pts),points=pts))
neighbors={}
for a,b in links:
    neighbors.setdefault(a,set()).add(b);neighbors.setdefault(b,set()).add(a)
triangles={tuple(sorted([a,b,c])) for a,b in links for c in neighbors[a]&neighbors[b]}
result=dict(features={i:len(v['uv']) for i,v in views.items()},tested_pairs=len(records),mutual_matches=sum(t['mutual'] for t in records),accepted_pairs=len(links),three_way_matches=len(triangles),pair_details=records)
print({k:v for k,v in result.items() if k!='pair_details'})
(D/'stereo.json').write_text(json.dumps(result,indent=1)+'\n')

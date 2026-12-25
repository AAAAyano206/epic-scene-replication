"""Coarse pose priors from body landmarks, independent image matches and triangulated points."""
import cv2,numpy as np,json,sys,itertools
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from pathlib import Path
D=Path(__file__).resolve().parents[1]
data=json.loads((D.parent/'2026-12-25-parallax/cameras.json').read_text())
P=data['geometry']
# x = forward, y = left. Observation grid is 480x320; no source pixels are published.
P['deck']=[-2.15,0,.71]
obs={
3:(54,dict(fl=[242,210],rl=[409,181],ftl=[244,179],fbl=[239,244],rtl=[411,153],rbl=[407,213],mirrorl=[296,153],lampol=[197,181],lampil=[146,198],badge=[102,201],glassl=[239,159],roofl=[285,117])),
4:(36,dict(fl=[314,208],rl=[426,171],ftl=[318,167],fbl=[308,250],rtl=[428,138],rbl=[422,205],mirrorl=[354,143],lampol=[272,184],lampil=[216,202],badge=[151,205],glassl=[298,153],roofl=[331,103])),
5:(0,dict(mirrorr=[109,126],mirrorl=[360,123],lampor=[117,153],lampir=[155,176],lampol=[356,153],lampil=[321,176],glassr=[131,124],glassl=[337,123],roofl=[310,88],roofr=[164,88],badge=[238,183],lip=[238,238])),
6:(0,dict(mirrorr=[117,120],mirrorl=[355,118],lampor=[126,161],lampir=[164,188],lampol=[351,161],lampil=[313,188],glassr=[140,128],glassl=[332,128],roofl=[305,82],roofr=[168,82],badge=[239,197],lip=[237,243])),
7:(-42,dict(fr=[179,208],rr=[66,168],ftr=[177,171],fbr=[183,249],rtr=[66,141],rbr=[69,204],mirrorr=[136,146],lampor=[216,176],lampir=[270,198],glassr=[199,152],roofr=[155,103],badge=[338,197])),
8:(-59,dict(fr=[263,212],rr=[78,192],ftr=[261,180],fbr=[267,249],rtr=[75,164],rbr=[80,224],mirrorr=[206,156],lampor=[315,183],lampir=[359,197],glassr=[270,159],roofr=[201,123],badge=[404,194])),
9:(-73,dict(fr=[305,209],rr=[105,202],ftr=[304,182],fbr=[306,239],rtr=[105,175],rbr=[106,228],mirrorr=[251,174],lampor=[354,185],glassr=[299,166],roofr=[248,138])),
10:(-91,dict(fr=[334,220],rr=[137,219],ftr=[334,195],fbr=[335,242],rtr=[137,192],rbr=[138,242],mirrorr=[283,180],lampor=[365,196],glassr=[324,180],roofr=[282,157])),
11:(-105,dict(fr=[352,208],rr=[165,214],ftr=[351,183],fbr=[352,230],rtr=[163,185],rbr=[166,239],mirrorr=[309,173],tailor=[123,184],glassr=[343,177],roofr=[301,148])),
12:(-124,dict(fr=[373,206],rr=[228,221],ftr=[373,184],fbr=[372,228],rtr=[228,191],rbr=[229,252],mirrorr=[345,176],tailor=[197,190],tailir=[149,184],piper=[150,207],pipel=[118,205],deck=[139,185])),
13:(-141,dict(fr=[385,177],rr=[274,202],ftr=[387,148],fbr=[384,205],rtr=[274,167],rbr=[276,239],mirrorr=[369,139],piper=[176,184],pipel=[112,182],tailor=[241,167],tailir=[192,157],deck=[147,160])),
14:(-155,dict(fr=[418,170],rr=[327,210],ftr=[418,138],fbr=[419,200],rtr=[328,168],rbr=[327,258],mirrorr=[409,130],piper=[215,186],pipel=[121,181],tailor=[302,166],tailir=[238,151],deck=[169,159])),
15:(180,dict(pipel=[177,186],piper=[305,186],tailol=[95,149],tailor=[385,149],tailil=[169,140],tailir=[315,140],deck=[241,154],mirrorl=[113,95],mirrorr=[370,95],rearbase=[242,243])),
16:(180,dict(pipel=[181,171],piper=[306,171],tailol=[101,137],tailor=[380,137],tailil=[171,126],tailir=[311,126],deck=[241,141],rearbase=[241,233])),
17:(150,dict(fl=[79,168],rl=[184,207],ftl=[78,142],fbl=[80,198],rtl=[182,167],rbl=[186,247],mirrorl=[90,128],pipel=[293,179],piper=[374,167],tailol=[213,163],tailil=[278,153],deck=[329,152])),
18:(123,dict(fl=[89,190],rl=[270,208],ftl=[89,164],fbl=[89,214],rtl=[267,175],rbl=[272,241],mirrorl=[128,150],pipel=[368,181],piper=[404,170],tailol=[313,164],tailil=[367,151],deck=[382,157])),
19:(103,dict(fl=[120,204],rl=[327,210],ftl=[120,181],fbl=[121,229],rtl=[328,180],rbl=[327,238],mirrorl=[169,171],tailol=[369,177],glassl=[142,168],roofl=[197,138])),
20:(89,dict(fl=[140,212],rl=[360,209],ftl=[141,185],fbl=[141,238],rtl=[363,178],rbl=[361,238],mirrorl=[191,176],lampol=[98,195],glassl=[147,169],roofl=[199,141]))}
def cam(q):
    az,horiz,h,pitch,roll,pan,f=q
    a=np.deg2rad(az);c=np.array([np.cos(a)*horiz,np.sin(a)*horiz,h])
    a+=np.deg2rad(pan)
    v=np.array([-np.cos(a),-np.sin(a),-np.tan(np.deg2rad(pitch))]);v/=np.linalg.norm(v)
    u=np.cross(v,[0,0,1]);u/=np.linalg.norm(u)
    r=np.array([u,np.cross(u,v),-v]).T@Rotation.from_euler('z',roll,degrees=True).as_matrix()
    return c,r,f
def project(q,x):
    c,r,f=cam(q);v=(np.array(x)-c)@r
    return [240,160]+v[...,:2]*[-f,f]/v[...,2,None]
def pose(i):
    az,m=obs[i];X=np.array([P[k] for k in m]);uv=np.array(list(m.values()))
    scale=780
    def error(t):return np.r_[(project(t,X)-uv).ravel(),(t[0]-az)/4,t[4]*1.5,(t[-1]-scale)/140,t[5]/3]
    q=least_squares(error,[az,8.,1.3,5,0,0,scale],loss='soft_l1',f_scale=3,bounds=([az-26,2.8,.13,-16,-6,-17,230],[az+26,27,4.5,37,6,17,2200])).x
    return q,np.median(np.linalg.norm(project(q,X)-uv,axis=1))
pose_map={i:pose(i) for i in obs}
brief={i:dict(prior_angles=obs[i][0],params=t.tolist(),median_px=round(float(e),3)) for i,(t,e) in pose_map.items()}
print('poses',len(brief),[k['median_px'] for k in brief.values()])
(D/'log/cameras.json').write_text(json.dumps(brief,indent=1)+'\n')
# Use real images only for numerical observations. Reject background with a coarse volume.
cv2.setNumThreads(2)
origin=Path(sys.argv[1])
fingerprints=json.loads((D/'log/gallery.json').read_text())
import hashlib
X=np.array(list(itertools.product([-2.28,2.28],[-1.04,1.04],[.045,1.16])))
features={}
for i in obs:
    src=origin/f'bat-{i:02}.jpg'
    assert hashlib.sha256(src.read_bytes()).hexdigest()==fingerprints[i]['sha256']
    b=cv2.imread(str(src),0)
    b=cv2.resize(b,(1200,800),interpolation=cv2.INTER_AREA)
    mask=np.zeros_like(b)
    cv2.fillConvexPoly(mask,cv2.convexHull(np.int32(2.5*project(pose_map[i][0],X))),255)
    kp,d=cv2.SIFT_create(nfeatures=3600,contrastThreshold=.026).detectAndCompute(b,mask)
    features[i]=(np.array([k.pt for k in kp])/2.5,np.sqrt(d/np.maximum(d.sum(axis=1,keepdims=True),1)))
def mutual(i,j):
    def match(i,j):
        pairs=cv2.BFMatcher().knnMatch(features[i][1],features[j][1],k=2)
        return {a.queryIdx:a.trainIdx for a,b in pairs if a.distance<.78*b.distance}
    a,b=match(i,j),match(j,i)
    return {x:y for x,y in a.items() if b.get(y)==x}
matches={(i,j):mutual(i,j) for i,j in itertools.combinations(obs,2) if j-i<=3}
counts=dict(closed=0,small_angle=0,behind=0,bounds=0,reprojection=0,duplicate=0)
pts=[];occupied=set()
for i,j,k in itertools.combinations(obs,3):
    if k-i>3:continue
    for a,b in matches[i,j].items():
        h=matches[j,k].get(b)
        if h is None or matches[i,k].get(a)!=h:continue
        counts['closed']+=1
        pairs=[(i,a),(j,b),(k,h)]
        U=[features[n][0][idx] for n,idx in pairs]
        Q=[pose_map[n][0] for n,idx in pairs]
        C=[];V=[]
        for q,(x,y) in zip(Q,U):
            c,r,f=cam(q);v=r@np.array([x-240,160-y,-f]);C.append(c);V.append(v/np.linalg.norm(v))
        V=np.array(V);C=np.array(C)
        angle=np.rad2deg(np.arccos(np.clip(np.min(V@V.T),-1,1)))
        if angle<12:counts['small_angle']+=1;continue
        A=np.eye(3)-V[:,:,None]*V[:,None,:]
        p=np.linalg.solve(A.sum(0),np.einsum('nij,nj->i',A,C))
        if ((V*(p-C)).sum(axis=1)<=0).any():counts['behind']+=1;continue
        if abs(p[0])>2.28 or abs(p[1])>1.04 or not .045<p[2]<1.16:counts['bounds']+=1;continue
        error=max(np.linalg.norm(project(q,p)-u) for q,u in zip(Q,U))
        if error>4:counts['reprojection']+=1;continue
        cell=tuple(np.rint(p/.01))
        if cell in occupied:counts['duplicate']+=1;continue
        occupied.add(cell)
        pts.append(dict(xyz_m=p.round(5).tolist(),views=[i,j,k],angle=round(float(angle),2),max_px=round(float(error),3)))
result=dict(counts=counts,accepted=len(pts),links={f'{i}-{j}':len(v) for (i,j),v in matches.items()},points=pts)
(D/'log/tracks.json').write_text(json.dumps(result,indent=1)+'\n')
print(counts,len(pts))

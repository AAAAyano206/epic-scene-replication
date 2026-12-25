"""Sparse multi-view fit. Pixels refer to 560 x 375 working plates; y grows down."""
import numpy as np,json
from pathlib import Path
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
dest=Path(__file__).resolve().parents[1]
# +x points forward, +y to driver. Priors in metres on the same black hardtop.
P={'badge':[2.175,0,.533],'lip':[2.255,0,.115],'foreglass':[1.13,0,.766],
'deck':[-2.16,0,.724],'stop':[-2.144,0,.82],'rearbase':[-2.144,0,.123]}
for k,j in [('l',1),('r',-1)]:
 for n,x,y,z in [('f',1.179,.946,.34),('r',-1.453,.943,.357),
        ('ft',1.179,.917,.678),('fb',1.179,.899,.001),('rt',-1.453,.923,.711),('rb',-1.453,.9,.001),
        ('mirror',.43,1.014,.87),('roof',.26,.565,1.073),('glass',1.005,.714,.745),
        ('lampo',1.629,.844,.655),('lampi',2.019,.519,.535),('nose',2.12,.826,.211),
        ('tailo',-1.901,.839,.712),('taili',-2.118,.417,.766),('pipe',-2.214,.351,.525),('side',-1.886,.959,.464)]:
    P[n+k]=[x,j*y,z]
measurements={
0:(-49,dict(fr=[236,242],rr=[31,152],ftr=[229,174],fbr=[238,301],rtr=[29,103],rbr=[36,194],mirrorr=[154,129],glassr=[247,139],glassl=[431,114],roofr=[166,69],lampor=[312,199],lampir=[412,226],badge=[502,232],lip=[490,319],noser=[371,306])),
1:(0,dict(mirrorr=[105,89],mirrorl=[458,89],glassr=[123,112],glassl=[439,112],roofr=[177,40],roofl=[383,40],lampor=[92,171],lampol=[470,171],lampir=[158,222],lampil=[403,222],noser=[102,304],nosel=[463,304],foreglass=[280,122],badge=[281,262],lip=[281,339])),
2:(51,dict(fl=[265,246],rl=[518,181],ftl=[267,184],fbl=[256,297],rtl=[529,133],rbl=[512,218],mirrorl=[359,149],glassl=[266,154],glassr=[141,117],roofl=[357,97],lampol=[181,201],lampil=[98,217],badge=[35,214],lip=[82,292],nosel=[132,298])),
7:(131,dict(fl=[30,166],rl=[255,262],ftl=[28,116],fbl=[36,205],rtl=[243,188],rbl=[254,330],mirrorl=[54,120],tailol=[342,205],tailil=[421,173],pipel=[456,230],piper=[531,199],sidel=[308,251],deck=[485,176],stop=[436,164])),
8:(180,dict(tailol=[54,174],tailor=[505,174],tailil=[151,163],tailir=[408,163],pipel=[171,245],piper=[387,245],sidel=[27,224],sider=[533,224],deck=[278,185],stop=[280,151],rearbase=[281,321])),
11:(-123,dict(fr=[520,184],rr=[260,267],ftr=[527,138],fbr=[518,224],rtr=[266,194],rbr=[256,332],mirrorr=[493,137],tailor=[173,210],tailir=[102,181],piper=[70,230],pipel=[16,203],sider=[193,251],deck=[52,179],stop=[94,172]))}
# Front emblem and rear script are withheld. No images embedded.
def basis(q):
 az,dist,h,pitch,roll,pan,f=q
 a=np.deg2rad(az); cam=np.array([np.cos(a)*dist,np.sin(a)*dist,h])
 a+=np.deg2rad(pan)
 v=np.array([-np.cos(a),-np.sin(a),-np.tan(np.deg2rad(pitch))]);v/=np.linalg.norm(v)
 side=np.cross(v,[0,0,1]);side/=np.linalg.norm(side)
 R=np.array([side,np.cross(side,v),-v]).T@Rotation.from_euler('z',roll,degrees=True).as_matrix()
 return cam,R,f
def project(q,x):
 c,r,f=basis(q);a=(np.array(x)-c)@r
 return np.array([280,187.5])+a[...,:2]*[-f,f]/a[...,2,None]
def calibrate():
 res={};params={}
 for i,(az,u) in measurements.items():
    use=[k for k in u if k not in ('deck','badge','rearbase','stop','lip')]
    x=np.array([P[k] for k in use]);uv=np.array([u[k] for k in use])
    def error(q):
        f=q[-1]
        return np.r_[(project(q,x)-uv).ravel(),(f-580)/32,q[4]*2.,(q[0]-az)*.39]
    opt=least_squares(error,[az,5.6,1.63,12,0,0,590],bounds=([az-28,3,.58,-5,-7,-18,300],[az+28,12,3.6,42,7,18,1350]),loss='soft_l1',f_scale=5)
    q=opt.x;params[i]=q;pos,r,f=basis(q)
    errors={n:round(float(np.linalg.norm(project(q,P[n])-xy)),2) for n,xy in u.items()}
    res[i]=dict(camera=q.tolist(),cam_to_world=np.column_stack([r,pos]).tolist(),anchors=len(use),p50_px=round(float(np.median([errors[k] for k in use])),2),errors=errors)
    print(i,np.round(q,2),res[i]['p50_px'],{k:v for k,v in errors.items() if v>13})
 # Triangulate front badge and rear lettering using the independent observations.
 def tri(k,js):
    def rr(x):return np.concatenate([project(params[i],x)-measurements[i][1][k] for i in js])
    m=least_squares(rr,P[k],loss='soft_l1',f_scale=5)
    return dict(xyz=m.x.round(5).tolist(),discrepancy_m=round(float(np.linalg.norm(m.x-P[k])),4),reprojection_px=np.linalg.norm(m.fun.reshape(-1,2),axis=1).round(2).tolist())
 holdout={k:tri(k,js) for k,js in [('badge',[0,1,2]),('deck',[7,8,11])]}
 print(holdout)
 (dest/'cameras.json').write_text(json.dumps(dict(working_size=[560,375],geometry=P,coordinates=measurements,fit=res,triangulation=holdout),indent=1)+'\n')
if __name__=='__main__':calibrate()

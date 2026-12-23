"""Compare coded videos on common physical supports, independently from the frozen gate."""
from pathlib import Path
import json,sys,cv2 as cv,numpy as np
cv.setNumThreads(1)
G=Path(__file__).resolve().parents[1];D=G.parent
def folder(n):
    return D/{'parent':'g41-bridge','direct':'g42-evolve','split':'g43-motion','finish':'g44-surface'}.get(n,'g46-evolve')
def q(values,p=95):return None if not values else round(float(np.percentile(values,p)),5)
def supports(cache,t,metal,impact):
    tag,part,_,_=cv.split(cv.imread(str(cache/f'support-{t:03}.png'),-1))
    car=tag==1
    outline=cv.morphologyEx(car.astype('u1'),cv.MORPH_GRADIENT,np.ones((15,15),'u1'))>0
    core=cv.dilate(np.uint8(metal[t]>0),np.ones((21,21),'u1'))>0
    hit=cv.resize(impact[t],(1344,768))[72:-72]>0
    wheel=(part==0)&car
    masks={'shell':outline&~core,'wheel':wheel,'door':(part==64)&car,'contact':hit&(car|outline),
           'vault':(tag==2)&~car,'metal':metal[t]>0}
    parts=cv.connectedComponentsWithStats(wheel.astype('u1'),8)
    return masks,parts
def match(a,b,masks,parts):
    pts=[];labels=[];record={}
    for k,mask in masks.items():
        rec=dict(visible=int(mask.sum()),tracked=0)
        record[k]=rec
        if rec['visible']<24:continue
        rec['mae']=round(float(cv.absdiff(a,b)[mask].mean()),5)
        points=cv.goodFeaturesToTrack(a,140,.003,5,mask=mask.astype('u1'),blockSize=5)
        if points is None:continue
        pts.extend(points)
        labels.extend([k]*len(points))
    labels=np.array(labels);pts=np.asarray(pts,'f')
    params=dict(winSize=(13,13),maxLevel=2,minEigThreshold=1e-5)
    z,ok,er=cv.calcOpticalFlowPyrLK(a,b,pts,None,**params)
    r,rev,_=cv.calcOpticalFlowPyrLK(b,a,z,None,**params)
    good=(ok[:,0]>0)&(rev[:,0]>0)&(er[:,0]<30)&(np.linalg.norm(r-pts,axis=2)[:,0]<1.)
    vec=(z-pts)[:,0];mag=np.linalg.norm(vec,axis=1)
    for k in masks:
        use=(labels==k)&good
        rec=record[k]
        rec.update(points=int((labels==k).sum()),tracked=int(use.sum()))
        if use.sum()<3:continue
        rec.update(p95=q(mag[use].tolist()),median=q(mag[use].tolist(),50))
        if k!='wheel':continue
        n,lab,stats,centers=parts
        xy=np.rint(pts[:,0]).astype('i')
        ids=lab[xy[:,1],xy[:,0]]
        rec['wheels']=[]
        for j in range(1,n):
            if stats[j,-1]<130:continue
            u=use&(ids==j)
            if u.sum()<4:continue
            shift=np.median(vec[u],axis=0)
            rec['wheels'].append(dict(projected_center=centers[j].tolist(),points=int(u.sum()),shift=shift.tolist(),magnitude=float(np.linalg.norm(shift))))
    return record
def main(tag,cache):
    out=G if tag=='direct' else folder(tag)
    metal=np.load(D/'g37-asset/evidence/asset-buffer.npz')['mask']
    impact=np.load(D/'evidence/pulse.npz')['contact']
    rows=[[]for i in range(6)]
    caps=[[cv.VideoCapture(str(folder(s)/f'outputs/{s}-{i}.mp4'))for s in ('parent',tag)] for i in range(6)]
    sanity=None
    for t in range(96):
        if t in range(22,96): masks,parts=supports(cache,t,metal,impact)
        for i,(va,vb)in enumerate(caps):
            if t<22:assert va.grab() and vb.grab();continue
            a,b=[cv.cvtColor(v.read()[1],cv.COLOR_BGR2GRAY)for v in (va,vb)]
            if t==34 and i==3:
                static=match(a,a,masks,parts)
                shift=match(a,cv.warpAffine(a,np.float32([[1,0,3],[0,1,0]]),(1344,624)),masks,parts)
                sanity={k:[static[k].get('median'),shift[k].get('median')]for k in masks}
                assert sanity['shell'][0]<.01 and 2.85<sanity['shell'][1]<3.15
            rows[i].append(dict(frame=t,parts=match(a,b,masks,parts)))
    for pair in caps:
        for v in pair:v.release()
    summary=[]
    for i,frames in enumerate(rows):
        def window(k,lo,hi):
            values=[f['parts'][k]for f in frames if lo<=f['frame']<hi]
            valid=[r['p95']for r in values if r.get('p95')is not None]
            return dict(usable=len(valid),frames=len(values),p95_of_p95=q(valid),peak=max(valid,default=None),
                        coverage=round(sum(r['tracked']for r in values)/max(1,sum(r.get('points',0)for r in values)),4))
        wheels=[x['magnitude']for f in frames if 31<=f['frame']<39 for x in f['parts']['wheel'].get('wheels',[])]
        summary.append(dict(index=i,roll=window('shell',31,39),hardware=window('metal',31,39),wheel=window('wheel',31,39),
                wheel_center_proxy=q(wheels),wheel_count=len(wheels),contact=window('contact',39,54),door=window('door',22,39),
                vault=window('vault',31,54),slide=window('shell',54,96)))
    (out/'evidence'/f'{tag}-anchors.json').write_text(json.dumps(dict(sanity=sanity,summary=summary,frames=rows),separators=(',',':'))+'\n')
    print(tag,[(x['roll']['p95_of_p95'],x['wheel_center_proxy'],x['slide']['p95_of_p95'])for x in summary])
if __name__=='__main__':main(sys.argv[1],Path(sys.argv[2]))

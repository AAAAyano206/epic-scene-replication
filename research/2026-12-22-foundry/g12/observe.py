"""Immutable screen. Do not accept a picture on edge contrast or frame differences alone."""
from pathlib import Path
import cv2 as cv,numpy as np,json,sys,hashlib
from condition import masks,D
cv.setNumThreads(1)
def read(p):return json.loads(p.read_text())
def dump(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pair(paths):
    caps=[cv.VideoCapture(str(p)) for p in paths]
    frames=[];prev=None
    for i in range(96):
        im=[c.read()[1] for c in caps]
        assert all(f.shape==(624,1344,3) for f in im)
        err=cv.absdiff(*im)
        if i in range(31,39):
            w=masks(i)
            # Match visible seams only. Mask is fixed across all takes at a given timestamp.
            roi=(w[:3].max(0)>.09)
            assert roi.sum()>50
            old=w[3]>.09
        elif i in range(38,56):
            roi=np.zeros((624,1344),bool);roi[365:535,495:862]=True
            old=None
        else:roi=None;old=None
        row=dict(frame=i,diff=float(err.mean()),background=float(err[:150].mean()))
        if i in range(38,56):row['roof']=float(err[365:535,495:862].mean())
        if i in range(31,39):
            row['panel']=float(err[roi].mean())
            row['old']=float(err[old].mean()) if old.any() else None
            vals=[]
            for frame in im:
                g=cv.cvtColor(frame,cv.COLOR_BGR2GRAY)
                strength=cv.magnitude(cv.Sobel(g,cv.CV_32F,1,0),cv.Sobel(g,cv.CV_32F,0,1))
                vals.append(float(strength[roi].mean()))
            row['edge']=vals
        if prev is not None:row['clock']=[float(cv.absdiff(u,v).mean()) for u,v in zip(im,prev)]
        prev=im;frames.append(row)
    for cap in caps:cap.release()
    clock=[]
    for j in range(2):
        a=np.asarray([r['clock'][j] for r in frames[1:]])
        clock.append(dict(still=int((a<1).sum()),abrupt=int((abs(np.diff(a))>6).sum()),last=float(a[-1])))
    sums={key:float(np.mean([v[key] for v in frames if v.get(key)!=None])) for key in ['panel','roof','background']}
    return dict(hashes=[sha(p) for p in paths],**sums,edge=np.mean([v['edge'] for v in frames if 'edge' in v],axis=0).tolist(),clock=clock,frames=frames)
def screen(stage,parent,child):
    ev=D/stage/'evidence'
    def path(stage,name):return D/stage/'outputs'/(name+'.mp4')
    pairset=pair([path(stage,k) for k in [parent,child]])
    jobs=read(ev/'jobs.json')
    assert pairset['hashes']==[jobs[k]['output'] for k in [parent,child]]
    prev={'g12':('g10','motion'),'g13':('g12','seams'),'g14':('g13','yieldbody')}
    if stage in prev:
        a,n=prev[stage]
        source=read(D/a/'evidence/jobs.json')[n]
        assert source['seed']==jobs[parent]['seed']
        if a!='g10':assert source['panels'][0]['condition_hash']==jobs[parent]['panels'][0]['condition_hash']
        noise=pair([path(a,n),path(stage,parent)])
        dump(ev/'repeat.json',noise)
    repeats=[read(D/k/'evidence/repeat.json') for k in ('g12','g13','g14') if int(k[1:])<=int(stage[1:])]
    floors={k:max(.0001,max(x[k] for x in repeats)) for k in ['panel','roof']}
    stronger={k:bool(pairset[k]>1.25*floors[k]) for k in floors}
    d=read(ev/'decision.json')
    severity={r['code']:r['severity'] for r in read(ev/(child+'-diagnosis.json'))['ranked_problems']}
    ref={r['code']:r['severity'] for r in read(D/'g10/evidence/motion-diagnosis.json')['ranked_problems']}
    rate=pairset['clock'][1]
    checks=dict(frozen_comparison=d['candidate_for_visual_review'],no_stalls=rate['still']==0,
         smooth=rate['abrupt']<=1,photography=severity['light_appearance_distance']<ref['light_appearance_distance']+5,
         above_repeat=stronger['panel'] if stage=='g12' else stronger['roof'] if stage=='g13' else all(stronger.values()))
    old=read(ev/'old-surface.json')['candidate']
    assert old['sha256']==jobs[child]['output']
    checks['old_visible_and_stable']=old['decision']=='no_growth_detected'
    gate=dict(stage=stage,parent=parent,child=child,checks=checks,thresholds=floors,above_noise=stronger,
         severity=severity,failed=[k for k,v in checks.items() if not v],
         disposition='send_for_review' if all(checks.values()) else 'reject',permit_expansion=False)
    dump(ev/'signal.json',pairset);dump(ev/'gate.json',gate)
    print(stage,gate['failed'],pairset['panel'],pairset['roof'],rate)
if __name__=='__main__':screen(*sys.argv[1:])

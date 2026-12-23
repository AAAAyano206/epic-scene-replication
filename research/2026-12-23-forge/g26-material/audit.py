"""Measure actual encoded pixels. Hold the real shots and F30–49 out of both fits."""
import cv2 as cv,numpy as np,sys,json,hashlib,subprocess as sp
from pathlib import Path
from observations import HERE,SRC,quant,sha
O=HERE/'outputs';E=HERE/'evidence'
def main(geo,extended=False):
    obs=json.loads((E/'observations.json').read_text())
    names=['source','exposure','material','angular','monotone']
    if extended:names=['source','centered','angular','material','monotone','exposure']
    if '--selective' in sys.argv:names=['source','selective','centered','angular']
    if '--final' in sys.argv:names=['neutral','tyre','selective','source']
    summary={}
    for name in names:
        src=SRC if name=='source' else O/(name+'-120.mp4')
        v=cv.VideoCapture(str(src));assert v.get(7)==480 and v.get(5)==120
        base=cv.VideoCapture(str(SRC));parts={k:[] for k in range(1,5)};delta={k:[]for k in parts};bgs=[];drift=[];meds={k:[] for k in parts};lights=[]
        for t in range(480):
            ok,f=v.read();ok2,b=base.read();assert ok and ok2
            p=np.load(geo/f'{t:03}.npz');roi=p['roi'];x,y=p['pos'];tag=roi[:,:,0];h,w=tag.shape
            if t%5==0:bgs.append(float(cv.absdiff(b[:,:400],f[:,:400]).mean()))
            f=f[y:y+h,x:x+w];b=b[y:y+h,x:x+w]
            g=cv.cvtColor(f,cv.COLOR_BGR2GRAY);s=cv.cvtColor(b,cv.COLOR_BGR2GRAY)
            u=g.astype('f')-s.astype('f')
            hot=(s>=(155 if '--selective' in sys.argv or '--final' in sys.argv else 225))&(tag>0)
            if hot.any():lights.extend(np.abs(u[hot]).tolist())
            for k in parts:
                mask=(tag==k)
                if mask.sum()>=30:
                    meds[k].append(abs(float(np.median(s[mask]))-float(np.median(g[mask]))))
                    delta[k].append([t,float(u[mask].mean())])
                    if 150<=t<250 and t%5==0:parts[k].append(f[mask][::7])
            if t%5==0:
                e0=cv.Canny(s,34,95);e1=cv.Canny(g,34,95)
                sel=(e0>0)&(tag>0)
                if sel.sum()>30:drift.append(np.percentile(cv.distanceTransform(255-e1,cv.DIST_L2,5)[sel],90))
        v.release();base.release()
        stats=[]
        for k,vals in parts.items():
            target=np.median([r['luma']for r in obs['real']if r['hold'] and r['group']==k],axis=0)
            q=quant(np.concatenate(vals));e=q-target
            v=np.array(delta[k]);dc=np.diff(v[:,1])[np.diff(v[:,0])==1]
            stats.append(dict(id=k,holdout_error=float(np.abs(e).mean()),centered_error=float(np.abs(e-np.median(e)).mean()),mean_luma_delta=float(v[:,1].mean()),adjacent_shift_p95=float(np.percentile(np.abs(dc),95)),frames=len(v),sampled_holdout_pixels=sum(map(len,vals))))
            if extended:
                refs=np.asarray([r['luma']for r in obs['real']if r['hold'] and r['group']==k])
                target0=np.median(refs-refs[:,32,None],axis=0)
                stats[-1].update(median_anchor_mae=float(np.mean(meds[k])),independent_centered_error=float(np.abs(q-q[32]-target0).mean()))
        rec=dict(balanced_mean=float(np.mean([r['holdout_error']for r in stats])),centered_mean=float(np.mean([r['centered_error']for r in stats])),parts=stats,background_rgb_mae=float(np.mean(bgs)),edge_p90_median=float(np.median(drift)),edge_p90_max=float(np.max(drift)))
        if extended:
            rec.update(independent_centered_mean=float(np.mean([r['independent_centered_error']for r in stats])),highlights_mae=float(np.mean(lights)) if lights else None,median_anchor_mae=float(np.mean([r['median_anchor_mae']for r in stats])))
        summary[name]=rec;print(name,round(rec['balanced_mean'],3),round(rec['centered_mean'],3),[round(r['mean_luma_delta'],2)for r in stats],rec['edge_p90_max'],flush=True)
        (E/('final-audit.json' if '--final' in sys.argv else 'selective-audit.json' if '--selective' in sys.argv else 'centered-audit.json' if extended else 'audit.json')).write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':main(Path(sys.argv[1]),'--extended' in sys.argv)

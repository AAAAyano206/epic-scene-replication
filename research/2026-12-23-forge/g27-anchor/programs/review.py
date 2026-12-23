"""Reuse frozen G20 and G23 checks unchanged, add symmetric and temporal regressions."""
import hashlib,importlib.util,sys,json
from pathlib import Path
import numpy as np,cv2 as cv
D=Path(__file__).resolve().parents[2]
R=D.parent/'2026-12-23-rebar'
cv.setNumThreads(1)
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def review(folder,name,cache):
    q=D/folder; e=q/'evidence'
    a=load('audit',D/'rsi/audit.py');a.D=q;a.E=e
    a.inspect(name,cache)
    h=load('location',D/'feedback/location.py');h.D=q
    (q/'feedback').mkdir(exist_ok=True)
    heat=h.audit(name,cache)
    clip=q/'outputs'/(name+'.mp4')
    par=D/'g27-anchor/outputs'/('anchor-'+name.split('-')[-1]+'.mp4')
    m=json.loads((e/(name+'-review.json')).read_text())
    rows=[];last=None
    videos=[cv.VideoCapture(str(p))for p in [R/'outputs/support.mp4',par,clip]]
    def distance(x):
        return cv.distanceTransform((x==0).astype('uint8'),cv.DIST_L2,5)
    for i in range(96):
        ref,parent,out=[cv.cvtColor(v.read()[1],cv.COLOR_BGR2GRAY)for v in videos]
        tag=cv.imread(str(cache/f'support-{i:03}.png'),-1)[:,:,0]
        focus=cv.dilate((tag==1).astype('u1'),np.ones((13,13),'u1'))>0
        edges=cv.Canny(out,34,95)
        support=distance(cv.Canny(ref,34,95))
        err=cv.absdiff(out,parent)
        residual=out.astype('f')-ref
        rect=cv.boundingRect((tag==1).astype('uint8'))
        rows.append(dict(frame=i,bbox=rect,reverse_outliers=float((support[(edges>0)&focus]>4).mean()),
          against_parent=float(err[focus].mean()),parent_all=float(err.mean()),
          dt=0 if last is None else float(np.abs(residual-last)[focus].mean())))
        last=residual
    for v in videos:v.release()
    stat=dict(m['stats'],prefix_mae=float(np.mean([r['parent_all']for r in rows[:39]])),
     roll_mae=float(np.mean([r['against_parent']for r in rows[31:39]])),
     unsupported_peak=heat['worst']['cluster'],unsupported_total=heat['outside'],supported_total=heat['inside'],
     reverse_p90=float(np.percentile([r['reverse_outliers'] for r in rows[31:54]],90)),
     flicker_proxy=float(np.median([r['dt']for r in rows[54:]])))
    obj=dict(metrics=stat,rows=rows,video_sha=sha(clip),ref_sha=sha(par),scorers={p.name:sha(p)for p in [D/'rsi/audit.py',D/'feedback/location.py',Path(__file__)]})
    (e/(name+'-extra.json')).write_text(json.dumps(obj,indent=1)+'\n')
    print(name,stat,flush=True)
if __name__=='__main__':review(sys.argv[1],sys.argv[2],Path(sys.argv[3]))

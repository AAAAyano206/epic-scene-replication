"""Fixed validation and same-clock V4/V5 screen sampling. All inference is local."""
from pathlib import Path
import csv,hashlib,json,sys,os,time
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'): os.environ[k]='1'
import cv2,numpy as np,onnxruntime as ort
from PIL import Image
cv2.setNumThreads(1)
base=Path(__file__).resolve().parent
root=base.parents[2]
u=root/'.runtime/recast-film-bench'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def loadcsv(p):
    with p.open() as f:return list(csv.DictReader(f))
def dumpcsv(p,rows):
    with p.open('w') as f:
        out=csv.DictWriter(f,list(rows[0]),lineterminator='\n');out.writeheader();out.writerows(rows)
def write(p,data):p.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
def ranks(x):
    v,inv,cnt=np.unique(x,return_inverse=True,return_counts=True)
    return ((cnt.cumsum()-(cnt-1)*.5)[inv])
def rho(a,b):
    return float(np.corrcoef(ranks(a),ranks(b))[0,1])
def stats(v):
    return dict(mean=round(float(v.mean()),4),p10=round(float(np.percentile(v,10)),4),median=round(float(np.median(v)),4),p90=round(float(np.percentile(v,90)),4))
class Score:
    def __init__(self):
        so=ort.SessionOptions();so.intra_op_num_threads=2;so.inter_op_num_threads=1
        self.cnn=ort.InferenceSession(str(u/'dbcnn_model.onnx'),sess_options=so,providers=['CPUExecutionProvider'])
        self.bri=cv2.quality.QualityBRISQUE_create(str(u/'brisque_model_live.yml'),str(u/'brisque_range_live.yml'))
        self.mean=np.array([.485,.456,.406],'f');self.std=np.array([.229,.224,.225],'f')
    def __call__(self,bgr):
        assert bgr.shape==(384,512,3),bgr.shape
        x=Image.fromarray(bgr[:,:,::-1]).resize((224,224),Image.Resampling.BICUBIC)
        xp=((np.asarray(x,dtype='f')/255.-self.mean)/self.std).transpose(2,0,1)[None]
        q=float(self.cnn.run(None,{'input':xp})[0].item())
        r=float(self.bri.compute(bgr)[0])
        assert np.isfinite(q+r)
        return dict(dbcnn=round(q,5),brisque=round(r,5))
def validation(scorer):
    start=time.monotonic()
    truth={d['dist_img']:d for d in loadcsv(u/'kadid.csv')}
    ids=__import__('random').Random(261215).sample(range(1,82),26)
    rows=[]
    for i,scene in enumerate(ids):
        for d in range(1+2*(i%13),min(3+2*(i%13),26)):
            for q in range(1,6):
                name=f'I{scene:02}_{d:02}_{q:02}.png';p=u/'kadid'/name;record=truth[name]
                assert record['ref_img']==name[:3]+'.png'
                bgr=cv2.imread(str(p))
                rows.append(dict(name=name,scene=scene,distortion=d,level=q,dmos=float(record['dmos']),sha256=sha(p),**scorer(bgr)))
        if (i+1)%5==0:print('benchmark',i+1,'of',len(ids),flush=True)
    assert len(rows)==250
    dumpcsv(base/'calibration.csv',rows)
    y=np.array([x['dmos'] for x in rows])
    groups=[np.where(np.array([r['scene'] for r in rows])==scene)[0] for scene in ids]
    result=dict(public_source='KADID-10k',samples=len(rows),reference_scenes=len(ids),dmos_sha256=sha(u/'kadid.csv'),scalar_range=stats(y),
        runtime=dict(numpy=np.__version__,cv2=cv2.__version__,onnxruntime=ort.__version__,pillow=Image.__version__),
        files={p.name:sha(p) for p in (u/'dbcnn_model.onnx',u/'dbcnn_model.onnx.data',u/'brisque_range_live.yml',u/'brisque_model_live.yml',base/'protocol.md')})
    for key,sign in [('dbcnn',1),('brisque',-1)]:
        x=np.array([r[key] for r in rows]);r=rho(x*sign,y)
        rng=np.random.default_rng(261215)
        sims=[]
        for _ in range(2000):
            idx=np.concatenate([groups[i] for i in rng.integers(0,len(ids),size=len(ids))]);sims.append(rho(x[idx]*sign,y[idx]))
        lo,hi=map(float,np.percentile(sims,[2.5,97.5]))
        result[key]=dict(direction=sign,raw=stats(x),srocc_with_orientation=round(r,5),ci95_by_scene=[round(lo,5),round(hi,5)],passed=bool(r>=.4 and lo>0),
            plcc_with_orientation=round(float(np.corrcoef(x*sign,y)[0,1]),5))
    result['runtime_s']=round(time.monotonic()-start,2)
    write(base/'validation.json',result);print(result,flush=True)
def screen(scorer,label,path,edit):
    start=time.monotonic();meta=json.loads((base/'validation.json').read_text())
    for n,digest in meta['files'].items():assert sha(base/n if n=='protocol.md' else u/n)==digest
    c=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
    assert c.isOpened() and int(c.get(7))==7200 and abs(c.get(5)-24)<1e-6
    assert int(c.get(3))==1280 and int(c.get(4))==600
    shots=json.loads(edit.read_text());k=0;rows=[]
    for f in range(7200):
        ok=c.grab();assert ok,f
        if f%12!=6:continue
        ok,im=c.retrieve();assert ok
        while k+1<len(shots) and f>=shots[k+1]['at']: k+=1
        crop=cv2.resize(im[:504,304:976],(512,384),interpolation=cv2.INTER_AREA)
        digest=hashlib.sha256(crop.tobytes()).hexdigest()
        rows.append(dict(frame=f,seconds=f/24,shot=k+1,take=shots[k]['take'],crop_sha256=digest,**scorer(crop)))
        if len(rows)%100==0:print(label,'samples',len(rows),flush=True)
    c.release();assert len(rows)==600
    dumpcsv(base/f'{label}.csv',rows)
    summary=dict(source=str(path.relative_to(root)),sha256=sha(path),edit=str(edit.relative_to(root)),edit_sha256=sha(edit),samples=len(rows),duration_s=300,width=1280,height=600,frame_rate=24,
        sampled_shots=len(set(r['shot'] for r in rows)),shots=len(shots),crop=[304,0,672,504],downsize=[512,384],sample_every=12,first=6,protocol_sha256=sha(base/'protocol.md'),runtime_s=round(time.monotonic()-start,2))
    old=loadcsv(base/'iv.csv') if label!='iv' else None
    if old:
        changed=np.array([l['crop_sha256']!=r['crop_sha256'] for l,r in zip(old,rows)])
        summary['changed_crops']=int(changed.sum())
    for key,sign in [('dbcnn',1),('brisque',-1)]:
        x=np.array([r[key] for r in rows]);summary[key]=dict(passed=meta[key]['passed'],raw=stats(x),
            lowest_frames=[int(rows[i]['frame']) for i in np.argsort(x*sign)[:12]])
        if old:
            xold=np.array([float(r[key]) for r in old])
            delta=x-xold
            summary[key].update(delta=stats(delta),changed_only_delta=stats(delta[changed]) if changed.any() else None,better=int((delta*sign>0).sum()),worse=int((delta*sign<0).sum()))
    write(base/f'{label}.json',summary);print(summary,flush=True)
if __name__=='__main__':
    scorer=Score()
    if sys.argv[1]=='validate':validation(scorer)
    else:screen(scorer,sys.argv[1],Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve())

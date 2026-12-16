"""Independent screening of a compact quality model against MOS naturalness labels."""
import os,sys,statistics,time,hashlib,collections,csv,json,itertools,subprocess as sp
from pathlib import Path
b=Path(__file__).resolve().parent
u=b.parents[3]/'.runtime/recast-naturalness'
for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS','MKL_NUM_THREADS']:os.environ[key]='1'
sys.path.insert(0,str(u/'pkgs'))
import numpy as np,scipy,torch
from scipy.stats import spearmanr,rankdata,pearsonr
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def setup():
    # Use FFmpeg for decoding instead of the optional torchaudio CLI. Network and forward are unchanged.
    src=u/'pkgs/distillmos/sqa.py'
    code=src.read_text().split('# file list inference')[0]
    assert code.count('import torchaudio')==1 and 'torchaudio.' not in code
    scope={'__file__':str(src)}
    exec(compile(code.replace('import torchaudio',''),str(src),'exec'),scope)
    return scope['ConvTransformerSQAModel']().eval()
def decode(f):
    wav=sp.check_output(['ffmpeg','-v','error','-nostdin','-threads','1','-i',str(f),'-ac','1','-ar','16000','-f','f32le','pipe:1'])
    return torch.from_numpy(np.frombuffer(wav,dtype='<f4').copy())
def paired(a,b):
    diffs=[(x['human']-y['human'],x['model']-y['model']) for x,y in zip(a,b) if x['file']==y['file'] and x['human']!=y['human']]
    return dict(n=len(diffs),agree=sum(x*y>0 for x,y in diffs),human_prefers_first=sum(x>0 for x,y in diffs),model_prefers_first=sum(y>0 for x,y in diffs))
def stats(rows):
    x=np.array([s['human'] for s in rows])
    y=np.array([s['model'] for s in rows])
    files=sorted(set(s['file'] for s in rows));n=len(files)
    groups=np.array([[i for i,r in enumerate(rows) if r['file']==name] for name in files])
    idx=groups[np.random.default_rng(261215).integers(0,n,(2000,n))].reshape(2000,-1)
    left,right=rankdata(x[idx],axis=1),rankdata(y[idx],axis=1)
    left-=left.mean(1,keepdims=True);right-=right.mean(1,keepdims=True)
    den=np.linalg.norm(left,axis=1)*np.linalg.norm(right,axis=1);ok=den>0
    boots=np.sum(left[ok]*right[ok],axis=1)/den[ok]
    return dict(n=len(x),human_mean=float(x.mean()),model_mean=float(y.mean()),mae=float(np.abs(x-y).mean()),spearman=float(spearmanr(x,y)[0]),pearson=float(pearsonr(x,y)[0]),spearman_bootstrap_95=np.percentile(boots,[2.5,97.5]).tolist())
if __name__=='__main__':
    t=time.monotonic()
    quality=setup()
    ratings=collections.defaultdict(list)
    with (u/'part.csv').open() as fd:
        for r in csv.DictReader(fd):
            if r['score_dimension']=='naturalness' and r['state']=='Approved':ratings[r['file_name']].append(int(r['score']))
    selected=json.loads((u/'selection.json').read_text());assert len(selected)==48
    for row in selected:
        tag=row['group'];path=u/(tag+'-'+row['file'])
        assert sha(path)==row['sha256']
        labels=ratings[tag+'/'+row['file']];assert labels
        samples=decode(path)
        with torch.inference_mode():score=quality(samples[None,:]).item()
        row.update(ratings=len(labels),human=statistics.mean(labels),model=score,seconds=len(samples)/16000)
    by={c:[x for x in selected if x['group']==c] for c in ('gt','wg','impl','expl')}
    pairs={a+'-'+z:paired(by[a],by[z]) for a,z in itertools.combinations(by,2)}
    met={c:stats(rows) for c,rows in by.items()}
    met['all']=stats(selected);met['generated']=stats(by['impl']+by['expl'])
    q=pairs['impl-expl']
    accept=met['all']['spearman']>=.5 and met['generated']['spearman']>=.4 and q['n']>0 and q['agree']/q['n']>=.65
    rec=dict(seed=261215,model='Distill-MOS 0.9.1 variant 7',torch=torch.__version__,numpy=np.__version__,scipy=scipy.__version__,weights_sha256=sha(u/'pkgs/distillmos/weights/distill_mos_v7.pt'),labels_sha256=sha(u/'part.csv'),protocol_sha256=sha(b/'protocol.md'),
             total_ratings=sum(x['ratings'] for x in selected),total_seconds=sum(x['seconds'] for x in selected),accept=accept,metrics=met,pairs=pairs,rows=selected)
    (b/'results.json').write_text(json.dumps(rec,indent=2,allow_nan=False)+'\n')
    print('ratings',rec['total_ratings'],'elapsed',time.monotonic()-t,'accepted',accept)
    print(met['all'],met['generated'],q)

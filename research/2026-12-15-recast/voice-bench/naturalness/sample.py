"""Deterministic four-way within-text sample of LJS-MOS-120, only aggregated ratings retained."""
from pathlib import Path
import csv,random,subprocess as sp,concurrent.futures as fu,hashlib,json,time,statistics
b=Path(__file__).resolve().parent
u=b.parents[3]/'.runtime/recast-naturalness'
commit='cfe4515a877847a6814d75675f460676d7b9a906'
url='https://huggingface.co/datasets/stefantaubert/ljs-mos-120/resolve/'+commit+'/train/'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def get(src,f):
    if not f.exists():
        tmp=f.with_suffix('.part')
        sp.run(['curl','-fsSL','--max-time','50','--retry','2','--retry-all-errors','-o',tmp,src],check=True)
        tmp.replace(f)
    return f
def fetch(pair):
    cond,txt=pair
    file=get(url+cond+'/'+txt,u/(cond+'-'+txt))
    return dict(file=txt,group=cond,sha256=sha(file))
if __name__=='__main__':
    start=time.monotonic();u.mkdir(exist_ok=True,parents=True)
    tree=get('https://huggingface.co/api/datasets/stefantaubert/ljs-mos-120/revision/'+commit,u/'ljs-mos-120.json')
    meta=json.loads(tree.read_text());assert meta['sha']==commit
    names=sorted(i['rfilename'].split('/')[-1] for i in meta['siblings'] if i['rfilename'].startswith('train/gt/'))
    assert len(names)==120
    chosen=random.Random(261215).sample(names,12)
    pairs=[(cond,txt) for txt in chosen for cond in ['gt','wg','impl','expl']]
    print(chosen,flush=True)
    with fu.ThreadPoolExecutor(max_workers=3) as ex:
        rows=[]
        for i,r in enumerate(ex.map(fetch,pairs),1):
            rows.append(r)
            if i%4==0:print(i,round(time.monotonic()-start,2),flush=True)
    (u/'selection.json').write_text(json.dumps(rows,indent=2))
    print(sha(get(url+'metadata.csv',u/'part.csv')),flush=True)

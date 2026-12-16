"""Frozen Mandarin voice identity audit. Pair labels calibrate a binary same-speaker test only."""
import os,sys,csv,re,itertools,json,time,hashlib,struct,argparse,subprocess as sp
from pathlib import Path
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):os.environ[key]='1'
b=Path(__file__).resolve().parent
root=b.parents[2]
u=root/'.runtime/recast-voice-bench'
sys.path.insert(0,str(u/'pkgs'))
import numpy as np
import parselmouth as pm
RATE=16000
def sha(path):
    with path.open('rb') as fin:return hashlib.file_digest(fin,'sha256').hexdigest()
def save(name,d):
    (b/name).write_text(json.dumps(d,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
def read(name):
    return json.loads((b/name).read_text())
def unpack(file):
    return np.frombuffer(sp.check_output(['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(file),'-map','0:a:0','-ar',str(RATE),'-ac','1','-f','f32le','pipe:1']),dtype='<f4')
def unit(X):return X/np.linalg.norm(X,axis=-1,keepdims=True).clip(min=1e-9)
class Network:
    def __enter__(self):
        self.proc=sp.Popen([root/'.runtime/redline-voice/neural/venv/bin/python',b/'extract.py'],stdin=sp.PIPE,stdout=sp.PIPE)
        return self
    def __exit__(self,*args):
        self.proc.stdin.close()
        assert self.proc.wait(timeout=30)==0
        self.proc.stdout.close()
    def embed(self,x):
        inp=(x*(0.8/max(1e-8,np.max(np.abs(x))))).astype('<f4')
        self.proc.stdin.write(struct.pack('<I',len(x))+inp.tobytes());self.proc.stdin.flush()
        out=np.frombuffer(self.proc.stdout.read(192*4),dtype='<f4').astype(float)
        assert out.shape==(192,) and np.linalg.norm(out)>0
        return unit(out)
def window(w):
    frames=len(w)//320
    if not frames:return 0,0
    e=np.mean(w[:320*frames].reshape(frames,320)**2,axis=1)
    ids=np.flatnonzero(e>max(1e-9,e.max()*1e-3))
    if len(ids)==0:return 0,0
    a=max(0,ids[0]*320-800);z=min(len(w),ids[-1]*320+1120)
    if z-a>3*RATE:
        a=(a+z-3*RATE)//2;z=a+3*RATE
    return int(a),int(z)
def pitch(x):
    f0=pm.Sound(x.astype(float),sampling_frequency=RATE).to_pitch_ac(time_step=.01,pitch_floor=65,pitch_ceiling=450).selected_array['frequency']
    voiced=f0[f0>0]
    if len(voiced)<10:return {'f0_hz':None,'span_semitones':None}
    lo,med,hi=np.percentile(voiced,[10,50,90])
    return {'f0_hz':round(float(med),2),'span_semitones':round(float(12*np.log2(hi/lo)),2)}
def pairs(X,names):
    xy=np.stack(np.triu_indices(len(names),1),axis=0)
    i,j=xy
    eq=names[i]==names[j]
    sims=(X@X.T)[i,j]
    return sims[eq],sims[~eq]
def choose(same,diff):
    vals=np.unique(np.r_[same,diff])
    candidates=(vals[:-1]+vals[1:])/2
    correct=(len(same)-np.searchsorted(np.sort(same),candidates))*len(diff)+np.searchsorted(np.sort(diff),candidates)*len(same)
    best=candidates[correct==max(correct)]
    return float(best[len(best)//2])
def desc(v):
    q=np.percentile(v,[10,50,90])
    return dict(n=len(v),p10=round(float(q[0]),5),median=round(float(q[1]),5),p90=round(float(q[2]),5))
def summary(raw,names,thr):
    X=unit(np.array(raw));names=np.array(names);roles=sorted(set(names))
    same,diff=pairs(X,names)
    hit=float((same>=thr).mean());reject=float((diff<thr).mean())
    role_details={}
    predictions=[]
    for i,(name,v) in enumerate(zip(names,X)):
        scores={}
        for role in roles:
            idx=(names==role)&(np.arange(len(names))!=i)
            if idx.any():scores[role]=float(unit(X[idx].mean(0))@v)
        if name not in scores:predictions.append(None);continue
        predictions.append(max(scores,key=scores.get))
    pred=np.array(predictions,dtype=object)
    centroids={n:unit(X[names==n].mean(0)) for n in roles}
    for role in roles:
        xx=X[names==role];subj=xx@xx.T
        within=subj[np.triu_indices(len(xx),1)]
        near=sorted(((float(a@centroids[role]),r) for r,a in centroids.items() if r!=role),reverse=True)
        role_details[role]=dict(n=len(xx),within=desc(within) if len(within) else None,within_accept=float((within>=thr).mean()) if len(within) else None,
                                nearest_role=near[0][1],nearest_centroid_cos=near[0][0],
                                loo_hits=int((pred[names==role]==role).sum()) if len(xx)>1 else None)
    between=[]
    for i,j in itertools.combinations(roles,2):
        sim=(X[names==i]@X[names==j].T).ravel()
        between.append(dict(roles=[i,j],centroid_cos=float(centroids[i]@centroids[j]),cross=desc(sim),false_matches=int((sim>=thr).sum())))
    return dict(same=desc(same),different=desc(diff),same_accepted=int((same>=thr).sum()),different_rejected=int((diff<thr).sum()),same_rate=hit,different_rate=reject,
                balanced_accuracy=(hit+reject)/2,loo_correct=int((pred==names).sum()),loo_count=int((pred!=None).sum()),roles=role_details,between=sorted(between,key=lambda x:-x['centroid_cos'])),predictions
def pitch_summary(rows):
    out={}
    for r in ['all']+sorted(set(x['role'] for x in rows)):
        subset=[x for x in rows if (r=='all' or x['role']==r) and x['f0_hz'] is not None]
        if subset:out[r]={col:desc([x[col] for x in subset]) for col in ['f0_hz','span_semitones']}
    return out
def calibrate(net):
    table=list(csv.DictReader((b/'sample.csv').open()))
    by={}
    for side in ('cal','test'):
        X=[];names=[];audit=[]
        for r in table:
            if r['group']!=side:continue
            f=u/Path(r['source']).name
            assert sha(f)==r['sha256']
            w=unpack(f);a,z=window(w)
            assert z-a>=8000
            w=w[a:z]
            X.append(net.embed(w));names.append(r['speaker'])
            audit.append(dict(role=r['speaker'],source=f.stem,seconds=(z-a)/RATE,**pitch(w)))
        assert len(X)==64 and len(set(names))==8
        if side=='cal':
            threshold=choose(*pairs(np.stack(X),np.array(names)))
        result,_=summary(X,names,threshold)
        by[side]=dict(metrics=result,pitch=pitch_summary(audit),windows=audit)
    assert not set(by['cal']['metrics']['roles']).intersection(by['test']['metrics']['roles'])
    lock=dict(model='3dspeaker_speech_campplus_sv_zh-cn_16k-common.onnx',model_sha256=sha(u/'full.onnx'),protocol_sha256=sha(b/'protocol.md'),
              manifest_sha256=sha(b/'sample.csv'),threshold=threshold,**by)
    save('calibration.json',lock)
    for side in ('cal','test'):print(side,threshold,{k:t for k,t in by[side]['metrics'].items() if k not in ('roles','between')})
def film(net,v,stem,mix,tsv):
    lock=read('calibration.json')
    assert sha(b/'protocol.md')==lock['protocol_sha256'] and sha(u/'full.onnx')==lock['model_sha256'] and sha(b/'sample.csv')==lock['manifest_sha256']
    assert lock['test']['metrics']['balanced_accuracy']>=0.8
    dry=unpack(stem);wet=unpack(mix)
    assert abs(len(dry)-len(wet))<RATE*.1
    roles=[];audit=[];skip=[];seen=set();E={'clean':[],'release':[]}
    for k,r in enumerate(csv.DictReader(tsv.open(),delimiter='\t'),1):
        role=r['role'];txt=r['text'];start=float(r['start']);end=float(r['end'])
        id_=(role,re.sub(r'\W+','',txt))
        if id_ in seen:
            skip.append(dict(i=k,reason='repeat',role=role,start=start));continue
        left=round(start*RATE);right=round(end*RATE)
        a,z=window(dry[left:right]);a+=left;z+=left
        if z-a<8000:
            skip.append(dict(i=k,reason='short',role=role,start=start));continue
        seen.add(id_)
        E['clean'].append(net.embed(dry[a:z]))
        E['release'].append(net.embed(wet[a:z]))
        audit.append(dict(i=k,role=role,start=start,end=end,window_s=[a/RATE,z/RATE],**pitch(dry[a:z])))
        roles.append(role)
    results={}
    for mode,item in E.items():
        results[mode],pred=summary(item,roles,lock['threshold'])
        for row,estimate in zip(audit,pred):row['pred_'+mode]=estimate
        print(v,mode,{k:t for k,t in results[mode].items() if k not in ('roles','between')})
        print(results[mode]['between'][:4])
    def file(f):return {'path':str(f.resolve().relative_to(root)),'sha256':sha(f)}
    record=dict(name=v,calibration_sha256=sha(b/'calibration.json'),threshold=lock['threshold'],stem=file(stem),mix=file(mix),tsv=file(tsv),
                utterances=len(audit),omitted=skip,pitch=pitch_summary(audit),windows=audit,**results)
    save(v+'.json',record)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('name');ap.add_argument('paths',type=Path,nargs='*')
    args=ap.parse_args()
    assert re.fullmatch('[a-z0-9-]+',args.name)
    start=time.monotonic()
    with Network() as nn:
        if args.name=='calibrate':calibrate(nn)
        else:film(nn,args.name,*args.paths)
    print('wall seconds',round(time.monotonic()-start,2))

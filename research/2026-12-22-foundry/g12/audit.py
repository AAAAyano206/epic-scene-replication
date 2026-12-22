"""Verify stream counts, input conditions, denoising interface receipts, and visible motion changes."""
from pathlib import Path
import subprocess as sp,numpy as np,cv2 as cv,hashlib,sys,json
D=Path(__file__).resolve().parents[1]
R=D.parent/'2026-12-22-rsi'
K=D.parent/'2026-12-22-keelson'
cv.setNumThreads(1)
def sha(p):
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
def check(stage):
    run=D/stage;ev=run/'evidence';media={};jobs={}
    names=sys.argv[2:4]
    media=read(ev/'media.json')
    for file,m in media.items():
        assert sha(run/file)==m['sha256']
    for name in names:
        cfg=read(ev/(name+'-settings.json'))
        a,b,j,client,gpu=(ev/(name+'.txt')).read_text().split()
        trace=[json.loads(x) for x in (ev/(name+'.ndjson')).read_text().splitlines()]
        assert cfg['steps']==14 and cfg['anchor']==.96 and cfg['frames']==107 and cfg['key']=='hero' and cfg['last']=='end'
        assert [x['step'] for x in trace if x['event']=='guide']==list(range(14))
        raw=next(x for x in trace if x['event']=='frames')
        code=next(x for x in trace if x['event']=='encoded')
        stem=cfg['map'].split('.')[0]
        assert raw['sha256']==sha(D/'g10/programs/motion.mp4')
        assert code['map_sha256']==sha(D/'g10/programs/gates.npz')
        events=[x for x in trace if x['event']=='value_edit']
        geo=[x for x in trace if x['event']=='panels']
        section={'motion':None,'seams':'g12','yieldbody':'g13','values':'g13','revise':'g15'}[stem]
        if section is not None:
            shape='yieldbody' if stem=='values' else stem
            assert len(geo)==1 and geo[0]['sha256']==sha(D/section/'programs'/(shape+'.panels.npz'))
            assert geo[0]['changed']>0 and geo[0]['early']>0
        else:assert not geo
        assert not any(x['event'] in ('geometry','internal','attention') for x in trace)
        if stem in ('values','revise'):
            assert [(x['step'],x['layer']) for x in events]==[(i,k) for i in range(2,13) for k in (12,24,36)]
            for x in events:
                assert x['program']==sha(run/'programs'/(stem+'.py')) and x['state']==sha(run/'programs'/(stem+'.attn.npz'))
                assert x['interface']==sha(D/'g14/intervention.py')
                assert x['qk_unchanged'] and x['early']>0
            assert max(x['rms'] for x in events)>0
        else:assert not events
        h=media['outputs/'+name+'.mp4']['sha256']
        assert read(ev/(name+'-flow.json'))['source_hash']==read(ev/(name+'.json'))['media']['sha256']==read(ev/(name+'-diagnosis.json'))['media']['sha256']==h
        jobs[name]=dict(job=j,seed=cfg['seed'],elapsed=int(b)-int(a),client=int(client),gpu=int(gpu),steps=14,internal=events,panels=geo,reused=False,output=h,
                        guide=raw['sha256'],mask=code['map_sha256'],prompt_sha=sha(D/'worker/timing.txt'))
    assert len(set(j['job'] for j in jobs.values()))==2 and len(set(j['seed']for j in jobs.values()))==1
    result={}
    for folder in ['outputs','takes']:
        caps=[cv.VideoCapture(str(run/folder/(n+'.mp4'))) for n in names]
        vals=[]
        for i in range(96):
            im=[cap.read()[1] for cap in caps]
            d=cv.absdiff(*[x[72:696] if x.shape[0]==768 else x for x in im])
            vals.append([i,float(d.mean()),float(d[190:558,233:952].mean()),float((d.max(2)>16).mean())])
        for cap in caps:cap.release()
        z=np.array(vals)
        result[folder]=dict(early_global_mae=z[:20,1].mean(),landing_mae=z[36:56,2].mean(),slide_mae=z[60:96,2].mean(),
                            landing_fraction_gt16=z[36:56,3].mean(),per_frame=vals)
    for name,item in [('media',media),('jobs',jobs),('delta',result)]:
        (ev/(name+'.json')).write_text(json.dumps(item,indent=2)+'\n')
    print('streams',len(media),'elapsed',sum(j['elapsed'] for j in jobs.values()),'roi',result['takes']['landing_mae'])
if __name__=='__main__':check(sys.argv[1])

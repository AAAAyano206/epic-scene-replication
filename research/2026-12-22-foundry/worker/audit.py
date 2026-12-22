"""Verify stream counts, input conditions, geometry interface receipts, and visible motion changes."""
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
    names=['base','geo'] if stage=='g4' else ['control','revise']
    for path in sorted(run.rglob('*.mp4')):
        info=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,avg_frame_rate,nb_frames,duration,codec_name','-of','json',str(path)]))['streams'][0]
        c=cv.VideoCapture(str(path));n=0
        while c.grab():n+=1
        c.release()
        assert n==int(info['nb_frames'])==(107 if path.parent.name=='takes' else 96)
        if n==96:
            assert float(info['duration'])==(16 if 'slow' in path.stem else 4)
        media[str(path.relative_to(run))]=dict(**info,sha256=sha(path),bytes=path.stat().st_size)
    for name in names:
        cfg=read(ev/(name+'-settings.json'))
        a,b,j,client,gpu=(ev/(name+'.txt')).read_text().split()
        trace=[json.loads(x) for x in (ev/(name+'.ndjson')).read_text().splitlines()]
        assert cfg['steps']==14 and cfg['anchor']==.96 and cfg['frames']==107 and cfg['key']=='hero' and cfg['last']=='end'
        assert [x['step'] for x in trace if x['event']=='guide']==list(range(14))
        raw=next(x for x in trace if x['event']=='frames')
        code=next(x for x in trace if x['event']=='encoded')
        assert raw['sha256']==sha(K/'inputs/held.mp4')
        assert code['map_sha256']==sha(R/'g1/inputs/load/gates.npz')
        events=[x for x in trace if x['event']=='geometry']
        if name=='base':assert not events
        else:
            event,=events
            p=D/'g4/programs' if name=='control' else run/'programs'
            s='geo' if name=='control' else name
            assert event['expr_sha256']==sha(p/(s+'.expr')) and event['file_sha256']==sha(p/(s+'.field.npz'))
            assert event['event_rms']>0 and event['outside_rms']==0
        h=media['outputs/'+name+'.mp4']['sha256']
        assert read(ev/(name+'-flow.json'))['source_hash']==read(ev/(name+'.json'))['media']['sha256']==read(ev/(name+'-diagnosis.json'))['media']['sha256']==h
        jobs[name]=dict(job=j,seed=cfg['seed'],elapsed=int(b)-int(a),client=int(client),gpu=int(gpu),steps=14,geometry=events,output=h,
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

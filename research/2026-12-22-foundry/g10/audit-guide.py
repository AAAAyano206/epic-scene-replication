"""Clock and consistency checks for the input films, not for generated output."""
from guide import *
def asjson(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
def samples(image,next_image,points):
    src=points.astype('f')
    kw=dict(winSize=(23,23),maxLevel=3,criteria=(cv.TERM_CRITERIA_COUNT|cv.TERM_CRITERIA_EPS,20,.02))
    dst,a,_=cv.calcOpticalFlowPyrLK(image,next_image,src,None,**kw)
    back,b,_=cv.calcOpticalFlowPyrLK(next_image,image,dst,None,**kw)
    ok=((a.ravel()>0)&(b.ravel()>0)&(np.linalg.norm(src-back,axis=1)<2.5))
    return dst-src,ok
def stats(path,t):
    desc=json.loads(sp.check_output(['ffprobe','-loglevel','error','-of','json','-show_entries','stream=codec_name,codec_type,width,height,avg_frame_rate,nb_frames,duration',str(path)]))
    stream,=desc['streams']
    assert (stream['width'],stream['height'],stream['avg_frame_rate'],int(stream['nb_frames']),float(stream['duration']))==(1344,624,'24/1',96,4.)
    cap=cv.VideoCapture(str(path))
    ok,base=cap.read();assert ok
    pts=np.mgrid[-28:29:7,-14:15:7].reshape(2,-1).T
    road=np.mgrid[1075:1275:9,455:565:10].reshape(2,-1).T
    out=[]
    for i in range(95):
        ok,nxt=cap.read();assert ok
        prev=cv.cvtColor(base,cv.COLOR_BGR2GRAY)
        frame=cv.cvtColor(nxt,cv.COLOR_BGR2GRAY)
        points=mk.points(t[i])['plate']*3+pts
        v,ok=samples(prev,frame,np.r_[points,road])
        p=v[:45][ok[:45]];r=v[45:][ok[45:]]
        entry=dict(i=i,mae=float(cv.absdiff(nxt,base).mean()),plate_points=len(p),road_points=len(r),
                   plate=float(np.median(np.linalg.norm(p,axis=1))) if len(p)>=15 else None,
                   relative=float(np.linalg.norm(np.median(p,0)-np.median(r,0))) if len(p)>=15 and len(r)>=50 else None)
        out.append(entry);base=nxt
    assert not cap.read()[0];cap.release()
    mae=np.array([b['mae'] for b in out])
    def stat(start,stop):
        d=out[start:stop]
        def med(k):
            a=[b[k] for b in d if b[k] is not None]
            return [len(a),float(np.median(a)) if a else None]
        return {k:med(k) for k in ['mae','plate','relative']}
    return dict(file=path.name,sha=sha(path),stream=stream,static_pairs=np.flatnonzero(mae<1).tolist(),
                min_mae=float(mae.min()),near_repeat_count=int((mae<1).sum()),
                heavy_stutter_count=int((abs(np.diff(mae))>6).sum()),differences_p95=float(np.percentile(abs(np.diff(mae)),95)),
                landing=stat(37,44),slide=stat(56,75),end=stat(75,95),rows=out)
if __name__=='__main__':
    t=clock()
    oldmaps,_=conditions(old)
    reference=np.load(R/'g1/inputs/load/gates.npz')
    assert all(np.array_equal(oldmaps[k],reference[k]) for k in oldmaps)
    current,offsets=conditions(t)
    gates=np.load(O/'gates.npz')
    assert all(np.array_equal(current[k],gates[k]) for k in current)
    align={n:dict(median_change_px=float(np.median(o)),peak_change_px=float(o.max()),peak_frame=int(np.argmax(o))) for n,o in zip(['plate','lamp','hub','sill','lock'],offsets[:,1:].T)}
    info=dict(old_guide_repeats=int((np.diff(old)==0).sum()),old_guide_skips=int((np.diff(old)==2).sum()),
              landing_source_stride=[float(x) for x in np.diff(t[37:45])],max_anchor_shift=align,
              calibration='same coefficients and 120 Hz ticks, old maps exactly recovered',
              flow_sha=sha(flowfile),gates_sha=sha(O/'gates.npz'),phase_sha=sha(O/'phase.csv'))
    for tag,path,clk in [('light',mk.src,np.arange(96)),('held',K/'inputs/held.mp4',old),('motion',O/'motion.mp4',t)]:
        d=stats(path,clk)
        asjson(E/(tag+'-clock.json'),d)
        info[tag]={k:v for k,v in d.items() if k!='rows'}
        print(tag,d['near_repeat_count'],d['min_mae'],d['differences_p95'],d['heavy_stutter_count'],d['end'],d['landing'])
    assert info['motion']['near_repeat_count']==0
    asjson(E/'guide-check.json',info)

"""Validate decoded pictures, continuous presentation times and locked audio."""
from edition import capture,c,sp,json,O,D,src,G
import hashlib
def frames(p):
    cap=capture(p);seq=[]
    while True:
        ok,a=cap.read()
        if not ok:break
        seq.append(hashlib.sha256(a).digest())
    cap.release()
    return seq
def audio(p):
    return sp.check_output(['ffmpeg','-v','error','-threads','2','-i',str(p),'-map','0:a','-f','hash','-hash','sha256','-']).decode().strip()
def pts(p,fps,count):
    samples=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=time_base:packet=pts','-of','json',str(p)]))
    n,d=map(int,samples['streams'][0]['time_base'].split('/'))
    stamps=sorted(int(row['pts']) for row in samples['packets'])
    assert len(stamps)==count and all(t*fps*n==i*d for i,t in enumerate(stamps)),p
def review():
    duration={'chase-slow':(24,1560),'chase-120':(120,1560),'foundry':(24,7200),'impact-120':(120,1560),'impact-slow':(24,1560),
              'impact-master':(24,312),'impact-action':(24,312),'comparison':(24,312),'longview':(24,192),'curbside':(24,120),'curbside-120':(120,600),'curbside-slow':(24,600)}
    for key,(fps,count) in duration.items():pts(O/(key+'.mp4'),fps,count)
    f=O/'foundry.mp4';seq=frames(f)
    assert len(seq)==len(set(seq))==7200
    assert audio(f)==audio(src)
    prior=frames(src)
    assert [i for i,(x,y) in enumerate(zip(prior,seq)) if x!=y]==list(range(6384,6864))
    native=frames(O/'impact-120.mp4')
    assert len(native)==len(set(native))==1560 and native==frames(O/'impact-slow.mp4')
    assert frames(O/'impact-action.mp4')==seq[6384:6696]
    from edition import take,view,cv,np
    def compare(movie,camera):
        cap=capture(O/movie);errors=[]
        for i in range(6120,7680,5):
            ok,rgb=cap.read()
            assert ok
            ref=take(i,camera(i))
            error=float(np.mean(cv.absdiff(cv.resize(rgb,(168,74),interpolation=cv.INTER_AREA),cv.resize(ref,(168,74),interpolation=cv.INTER_AREA))))
            errors.append(error)
        cap.release()
        assert max(errors)<6,(movie,max(errors))
        return dict(frames=len(errors),max_error=max(errors),mean_error=np.mean(errors))
    checked={k:compare(k,cam)for k,cam in [('impact-action.mp4',view),('impact-master.mp4',lambda i:'finish')]}
    assert len(set(frames(O/'longview.mp4')))==192
    assert len(set(frames(O/'curbside.mp4')))==120
    curb=frames(O/"curbside-120.mp4")
    assert len(set(curb))==600 and curb==frames(O/"curbside-slow.mp4")
    chase=frames(O/'chase-120.mp4')
    assert len(set(chase))==1560 and chase==frames(O/'chase-slow.mp4')
    meta=dict(chase_identical_slow=1560,curbside_identical_slow=600,changed_interval=[6384,6864],presentation_times_ok=True,unique_feature=7200,unchanged_decoded_audio=audio(f),
        native_matches_slow=1560,edited_matches_range=[6384,6696],wide_insert_range=[6504,6564],curb_range=[6564,6672],decoded_reference_error=checked,wide_frames=192,
        media={p.name:dict(sha256=c.sha(p),streams=c.probe(p))for p in [*O.glob('*.mp4'),*(D/'takes').glob('*.mp4')]})
    (D/'evidence/conform.json').write_text(json.dumps(meta,indent=2)+'\n')
    print('PASS 7200 1560 312 192',flush=True)
if __name__=='__main__':review()

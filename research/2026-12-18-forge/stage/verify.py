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
    duration={'forge':(24,7200),'impact-120':(120,1560),'impact-slow':(24,1560),
              'impact-action':(24,312),'comparison':(24,312),'longview':(24,192),'curbside':(24,120)}
    for key,(fps,count) in duration.items():pts(O/(key+'.mp4'),fps,count)
    f=O/'forge.mp4';seq=frames(f)
    assert len(seq)==len(set(seq))==7200
    assert audio(f)==audio(src)
    prior=frames(src)
    assert [i for i,(x,y) in enumerate(zip(prior,seq)) if x!=y]==list(range(6384,6864))
    native=frames(O/'impact-120.mp4')
    assert len(native)==len(set(native))==1560 and native==frames(O/'impact-slow.mp4')
    assert frames(O/'impact-action.mp4')==seq[6384:6696]
    assert len(set(frames(O/'longview.mp4')))==192
    assert len(set(frames(O/'curbside.mp4')))==120
    meta=dict(changed_interval=[6384,6864],presentation_times_ok=True,unique_feature=7200,unchanged_decoded_audio=audio(f),
        native_matches_slow=1560,single_matches_range=[6384,6696],wide_frames=192,
        media={p.name:dict(sha256=c.sha(p),streams=c.probe(p))for p in [*O.glob('*.mp4'),*(D/'takes').glob('*.mp4')]})
    (D/'evidence/conform.json').write_text(json.dumps(meta,indent=2)+'\n')
    print('PASS 7200 1560 312 192',flush=True)
if __name__=='__main__':review()

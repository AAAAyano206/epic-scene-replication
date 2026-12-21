"""Print the main camera, two aftermath views and the native-rate inspection reel."""
from printlab import D,P,S,Q,G,T,O,cv,np,stock,develop,json,sys,c
from cooling import fog
import shutil,subprocess as sp
F=D.parent/'2026-12-18-forge'
src=F/'outputs/forge.mp4'
c.D=D;c.T=Q;c.O=O;c.src=src
lut=np.array(json.loads((P/'evidence/print.json').read_text())['lut'],np.uint8)[:,None,:]

def capture(p):
    a=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert a.isOpened(),p
    return a

def view(i):
    # No edits inside the hit, roll, second landing or rebound.
    if 6720 <= i < 7020:return "square-print"
    return "groundside-print" if 7020 <= i < 7560 else "finish"

def take(i,folder):
    def frame(n):
        a=cv.imread(str(Q/folder/f'{n}.jpg'))
        assert a is not None,n
        return a
    mid=frame(i)
    if i==6120 or (folder!="finish" and i in {6720,7020}):return mid
    if folder=="finish" and i==7560:return mid
    return cv.addWeighted(cv.addWeighted(frame(i-1),.5,frame(i+1),.5,0),.57,mid,.43,0)

def aftermath():
    for i in range(6120,7680,5):
        yield take(i,view(i))
    for tag in ['left','right']:
        for i in range(1452,1536):
            a=cv.imread(str(Q/tag/f'{i}.jpg'));assert a is not None,(tag,i)
            yield cv.LUT(fog(stock(develop(a,i)),i,tag),lut)

def main():
    if not (Q/'opening.mp4').exists() or not (Q/'outro.mp4').exists():
        c.headtail()
    c.encode(Q/'reel.mp4',c.main_shot(),24,15,312)
    c.single()
    (O/'impact-action.mp4').replace(O/'impact-master.mp4')
    c.encode(Q/'reel.mp4',aftermath(),24,15,312)
    c.single()
    c.finish(Q/'reel.mp4',Q/'temp.mp4')
    c.cmd('-i',Q/'temp.mp4','-map','0','-c','copy','-metadata','title=双索·留一条路 | Foundry','-movflags','+faststart',O/'foundry.mp4')
    shutil.copyfile(src.with_suffix('.zh.srt'),O/'foundry.zh.srt')

def edit_report():
    by_camera={}
    records=[]
    for i in range(6120,7680):
        name=view(i)
        item=json.loads((Q/name/f'{i}.json').read_text())
        key={'finish':'rushes','square-print':'square','groundside-print':'groundside'}[name]
        assert item['frame']==i and not item['near_leaks'] and item['sha256']==c.sha(Q/key/f'{i}.jpg')
        records.append(item)
        by_camera.setdefault(key,[]).append(item)
    assert len(set(x['sha256']for x in records))==1560
    meta={key:dict(count=len(group),first=group[0]['frame'],last=group[-1]['frame'],
          mean_fraction=float(np.mean([r['fraction']for r in group])),
          mean_weight=float(np.mean([r['weight']for r in group])),
          near_leaks=sum(r['near_leaks']for r in group))for key,group in {**by_camera,'edit':records}.items()}
    meta['cuts']=[6720,7020,7560]
    print(meta,flush=True)
    (D/'evidence/edit.json').write_text(json.dumps(dict(**meta,frames=records),indent=1)+'\n')

def edited():
    edit_report()
    def native():
        for i in range(6120,7680):
            a=cv.imread(str(Q/view(i)/f'{i}.jpg'))
            assert a is not None,i
            yield a
    c.encode(O/'chase-slow.mp4',native(),24,15,120)
    c.cmd('-i',O/'chase-slow.mp4','-c','copy','-bsf:v','h264_metadata=tick_rate=240/1:fixed_frame_rate_flag=0,setts=pts=PTS/5:dts=DTS/5:duration=128','-r','120','-video_track_timescale','15360',Q/'action120.mp4')
    c.cmd('-i',Q/'action120.mp4','-ss','266','-t','13','-i',T.parent/'harbor/editorial/premiere/feature.wav','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','224k','-movflags','+faststart',O/'chase-120.mp4')

def side():
    c.cmd('-threads','2','-i',F/'outputs/impact-action.mp4','-threads','2','-i',O/'impact-master.mp4','-filter_complex_threads','2','-filter_complex','[0:v]scale=960:420:flags=lanczos[top];[1:v]scale=960:420:flags=lanczos[bottom];[top][bottom]vstack=2[v]','-map','[v]','-map','1:a','-threads','3','-crf','15','-c:v','libx264','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',O/'comparison.mp4')

def audit():
    rows=[]
    for i in range(6120,7680):
        row=json.loads((Q/'finish'/f'{i}.json').read_text())
        assert row['sha256']==c.sha(Q/'rushes'/f'{i}.jpg')
        assert row['frame']==i and not row['near_leaks']
        rows.append(row)
    assert len(set(x['sha256'] for x in rows))==1560
    report={'source':c.sha(D/'solve/state.npz'),
            'camera':c.sha(S/'solve/camera.npz'),'material':c.sha(D/'solve/strain.npz'),
            'source_movie':c.sha(src),'hdri':c.sha(Q.parent/'forge/light/urban.hdr'),
            'unique_renders':len(rows),'near_leaks':sum(x['near_leaks'] for x in rows)}
    for key in ('weight','fraction','raw'):
        v=np.array([r[key]for r in rows])
        if key=='raw':v=v/(1344*588)
        report[key]=dict(mean=v.mean(),median=np.median(v),minimum=v.min(),maximum=v.max(),empty=int((v==0).sum()))
    print(json.dumps(report,indent=2),flush=True)
    (D/'evidence/composite.json').write_text(json.dumps({**report,'frames':rows},indent=1)+'\n')

def rough():
    c.encode(Q/'rough.mp4',(c.read(i) for i in range(6120,7680,5)),24,14,312)

if __name__=='__main__':
    O.mkdir(exist_ok=True)
    for opt in sys.argv[1:]:
        {'main':main,'side':side,'slow':c.slow,'audit':audit,'rough':rough,'edited':edited}[opt]()

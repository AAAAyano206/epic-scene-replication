"""Print the main camera, two aftermath views and the native-rate inspection reel."""
from printlab import D,P,S,Q,G,T,O,cv,np,stock,develop,json,sys,c
from cooling import fog
import shutil,subprocess as sp
src=P/'outputs/grit.mp4'
c.D=D;c.T=Q;c.O=O;c.src=src
lut=np.array(json.loads((P/'evidence/print.json').read_text())['lut'],np.uint8)[:,None,:]

def capture(p):
    a=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert a.isOpened(),p
    return a

def aftermath():
    yield from c.main_shot()
    for tag in ['left','right']:
        for i in range(1452,1536):
            a=cv.imread(str(Q/tag/f'{i}.jpg'));assert a is not None,(tag,i)
            yield cv.LUT(fog(stock(develop(a,i)),i,tag),lut)

def main():
    if not (Q/'opening.mp4').exists() or not (Q/'outro.mp4').exists():
        c.headtail()
    c.encode(Q/'reel.mp4',aftermath(),24,15,312)
    c.single()
    c.finish(Q/'reel.mp4',Q/'temp.mp4')
    c.cmd('-i',Q/'temp.mp4','-map','0','-c','copy','-metadata','title=双索·留一条路 | Forge','-movflags','+faststart',O/'forge.mp4')
    shutil.copyfile(src.with_suffix('.zh.srt'),O/'forge.zh.srt')

def side():
    c.cmd('-threads','2','-i',P/'outputs/impact-action.mp4','-threads','2','-i',O/'impact-action.mp4','-filter_complex_threads','2','-filter_complex','[0:v]scale=960:420:flags=lanczos[top];[1:v]scale=960:420:flags=lanczos[bottom];[top][bottom]vstack=2[v]','-map','[v]','-map','1:a','-threads','3','-crf','15','-c:v','libx264','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',O/'comparison.mp4')

def audit():
    rows=[]
    for i in range(6120,7680):
        row=json.loads((Q/'finish'/f'{i}.json').read_text())
        assert row['sha256']==c.sha(Q/'rushes'/f'{i}.jpg')
        assert row['frame']==i and not row['near_leaks']
        rows.append(row)
    assert len(set(x['sha256'] for x in rows))==1560
    report={'source':c.sha(P/'solve/physics/state.npz'),
            'camera':c.sha(S/'solve/camera.npz'),'material':c.sha(D/'solve/strain.npz'),
            'source_movie':c.sha(src),'hdri':c.sha(Q/'light/urban.hdr'),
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
        {'main':main,'side':side,'slow':c.slow,'audit':audit,'rough':rough}[opt]()

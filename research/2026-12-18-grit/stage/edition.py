"""Edit from the prior locked sound master and original exterior stems."""
from lab import D,S,G,T,cv,np,stock,develop,json,sys
import conform as c
from plates import shots
from shutter import expose
from cooling import fog
from pathlib import Path
import shutil,subprocess as sp
O=D/'outputs';src=S/'outputs/slipway.mp4'
c.D=D;c.T=G;c.O=O;c.src=src
selected=G/'select.json'
def capture(p):
    a=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert a.isOpened(),p
    return a
def bookend(a,b):
    reel=capture(src)
    reel.set(1,a)
    picks=json.loads(selected.read_text()) if selected.is_file() else {}
    for shot in shots():
        if shot['start']<a or shot['end']>b:continue
        name=shot['name']
        take=capture(D/'takes'/picks[name]) if name in picks else None
        prev=None
        for i in range(shot['start'],shot['end']):
            ok,x=reel.read();assert ok,i
            if take is not None:
                ok,y=take.read();assert ok,i
                yield cv.resize(y,(1344,588),interpolation=cv.INTER_AREA)
            elif shot['src'].startswith('plate-'):
                if prev is None:
                    prev=x
                    continue
                yield stock(expose(prev,x))
                if i==shot['end']-1:yield stock(expose(x,prev))
                prev=x
            else:yield x
        if take is not None:take.release()
    reel.release()
def outsides():
    for a,b,fn in [(0,6384,'opening'),(6864,7200,'outro')]:
        c.encode(G/(fn+'.mp4'),bookend(a,b),24,14)
        assert int(c.probe(G/(fn+'.mp4'))[0]['nb_frames'])==b-a
        print(fn,b-a,flush=True)
def print_curve():
    lut=np.array(json.loads((D/'evidence/print.json').read_text())['lut'],np.uint8)[:,None,:]
    raw=c.read
    c.read=lambda i:cv.LUT(raw(i),lut)
    return lut
def aftermath():
    yield from c.main_shot()
    for tag in ['left','right']:
        for i in range(1452,1536):
            a=cv.imread(str(G/tag/f'{i}.jpg'));assert a is not None,(tag,i)
            yield cv.LUT(fog(stock(develop(a,i)),i,tag),lut)
def main():
    c.encode(G/'reel.mp4',aftermath(),24,15,312)
    c.single()
    c.finish(G/'reel.mp4',G/'temp.mp4')
    c.cmd('-i',G/'temp.mp4','-map','0','-c','copy','-metadata','title=双索·留一条路 | Grit','-movflags','+faststart',O/'grit.mp4')
    shutil.copyfile(src.with_suffix('.zh.srt'),O/'grit.zh.srt')
def side():
    c.cmd('-threads','2','-i',S/'outputs/impact-action.mp4','-threads','2','-i',O/'impact-action.mp4','-filter_complex_threads','2','-filter_complex','[0:v]scale=960:420:flags=lanczos[top];[1:v]scale=960:420:flags=lanczos[bottom];[top][bottom]vstack=2[v]','-map','[v]','-map','1:a','-threads','3','-crf','15','-c:v','libx264','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',O/'comparison.mp4')
def witness():
    def images():
        for i in range(6720,7680,5):
            a=cv.imread(str(G/'witness'/f'{i}.jpg'));assert a is not None,i
            yield stock(develop(a,i))
    c.encode(G/'long.mp4',images())
    c.cmd('-i',G/'long.mp4','-ss','271','-t','8','-i',T.parent/'harbor/editorial/premiere/feature.wav','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','224k','-movflags','+faststart',O/'longview.mp4')
if __name__=='__main__':
    if 'main' in sys.argv or 'slow' in sys.argv:lut=print_curve()
    for opt in sys.argv[1:]:
        {'outsides':outsides,'main':main,'side':side,'slow':c.slow,'wide':witness}[opt]()

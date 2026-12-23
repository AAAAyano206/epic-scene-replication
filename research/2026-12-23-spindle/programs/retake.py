"""Final combined candidate. Reduce the light transfer in the dent itself,
retain more softness at the boundary. Ejected, ageing sparks are dimmer."""
from afterglow import matched,ember,O,pr,m,skin,D,cv,np,json,module,measure
def regrade(t,x,ref):
    sharp=m.repair(t,x,ref)
    if not 22<=t<=43:return sharp
    soft=matched(t,x,ref)
    if t<25:return soft
    alpha=skin._tube(x.shape[:2],m.lines[t],51)[:,:,None]*.83
    return np.clip(soft+alpha*(sharp.astype('f')-soft),0,255).astype('u1')
if __name__=='__main__':
    ref=m.read(pr.F/'outputs/fold.mp4',31);v=cv.VideoCapture(str(O/'passive.mp4'))
    stats=[];name='seam';pipe=pr.encode(O/'seam.mp4')
    for t in range(96):
        ok,f=v.read();assert ok
        now=m.elastic(t,m.relight(t,regrade(t,f,ref),stats))
        frame=cv.addWeighted(now,.46,ember(t,now,stats),.54,0)
        pipe.stdin.write(frame.tobytes())
    v.release();pipe.stdin.close();assert pipe.wait()==0
    assert stats==json.loads((D/'evidence/track-active.json').read_text())
    checker=module(pr.C/'programs/screen.py');checker.O=O
    checker.slow(name);measure(name)
    raw,slow=[checker.inspect(O/(name+end+'.mp4')) for end in ('','-slow')]
    assert raw['decoded']==slow['decoded']
    (D/'evidence/seam-audit.json').write_text(json.dumps([raw,slow],indent=1)+'\n')

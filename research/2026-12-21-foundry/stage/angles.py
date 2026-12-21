"""Five seconds at 120 Hz at the curb. Wide camera at 24 Hz, identical world time."""
from printlab import Proof,D,P,S,Q,T,O,cv,np,json,sys,c,os
views={'square':(6720,7020,1,'first-hit'),'groundside':(7020,7620,1,'curbside'),'witness':(6720,7680,5,'longview')}

def init(tag):
    lab=Proof()
    if tag=='square':tag='witness'
    lab.bank=Q/'street'/tag
    lab.cam=np.load(Q/(tag+'.npz'))
    lab.world=lab.mist.m=lab.air.world=lab.cam['world']
    lab.lens=lab.air.lens=lab.cam['lens']
    lab.mist.f=lab.lens*(1344/36)
    return lab

def expose(tag):
    a,b,step,_=views[tag];lab=init(tag)
    dest=Q/(tag+'-print')
    dest.mkdir(exist_ok=True)
    for i in range(a,b,step):
        if not (Q/tag/f'{i}.jpg').exists() or not (Q/tag/f'depth/z{i}.png').exists():continue
        record=dest/f'{i}.json'
        if record.exists() and "underseal_pixels" in record.read_text() and (dest/f'{i}.jpg').exists() and json.loads(record.read_text())['sha256']==c.sha(Q/tag/f'{i}.jpg'):continue
        pic,row=lab.frame(i,Q/tag)
        assert not row['near_leaks']
        assert cv.imwrite(str(dest/f'{i}.jpg'),pic,[cv.IMWRITE_JPEG_QUALITY,99])
        record.write_text(json.dumps(row)+'\n')

def finish(tag):
    a,b,step,name=views[tag];dest=Q/(tag+'-print')
    rows=[json.loads((dest/f'{i}.json').read_text())for i in range(a,b,step)]
    assert len({r['sha256']for r in rows})==(b-a)//step
    (D/'evidence'/(tag+'.json')).write_text(json.dumps(rows,indent=1)+'\n')
    def at(i):
        m=cv.imread(str(dest/f'{i}.jpg'));assert m is not None
        return m
    def regular():
        for i in range(a,b,5):
            if step==5 or i==a:yield at(i)
            else:yield cv.addWeighted(cv.addWeighted(at(i-1),.5,at(i+1),.5,0),.57,at(i),.43,0)
    def mux(video,fn):
        c.cmd('-i',video,'-ss',266+(a-6120)/120,'-t',(b-a)/120,'-i',T.parent/'harbor/editorial/premiere/feature.wav',
              '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','224k','-movflags','+faststart',O/f'{fn}.mp4')
    c.encode(Q/(tag+'.mp4'),regular())
    mux(Q/(tag+'.mp4'),name)
    if step==1 and tag=='groundside':
        c.encode(O/'curbside-slow.mp4',(at(i)for i in range(a,b)),24,14,120)
        c.cmd('-i',O/'curbside-slow.mp4','-c','copy','-bsf:v','h264_metadata=tick_rate=240/1:fixed_frame_rate_flag=0,setts=pts=PTS/5:dts=DTS/5:duration=128',
              '-r','120','-video_track_timescale','15360',Q/'curb-native.mp4')
        mux(Q/'curb-native.mp4','curbside-120')
if __name__=='__main__':
    for tag in sys.argv[2:]:
        {'print':expose,'finish':finish}[sys.argv[1]](tag)

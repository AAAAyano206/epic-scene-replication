"""Preserve H3 chroma and smooth lighting while reducing within-frame edge drift."""
from picture import *
from picture import credit
from audit import grid,tile
def register(model,reference,gain,region=None):
    raw=cv.cvtColor(model,cv.COLOR_BGR2YCrCb)
    ref=cv.cvtColor(reference,cv.COLOR_BGR2GRAY)
    y=raw[:,:,0].astype('f')
    delta=ref-y
    low=cv.resize(delta,(672,312),interpolation=cv.INTER_AREA)
    low=cv.blur(cv.blur(low,(7,7)),(5,5))
    d=delta-cv.resize(low,(1344,624),interpolation=cv.INTER_LINEAR)
    alpha=gain+(1-gain)*np.clip((abs(d)-8.)/24.,0.,1.)
    if region is not None:np.maximum(alpha,region,out=alpha)
    raw[:,:,0]=np.clip(np.rint(y+alpha*d),0,255)
    return cv.cvtColor(raw,cv.COLOR_YCrCb2BGR)
def open120(p):
    cap=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
    assert abs(cap.get(5)-120)<.001 and cap.get(7)==690
    return cap
def preview():
    out=[]
    caps=[open120(D.parent/'2026-12-21-parallax/outputs'/f)for f in ('guide-120.mp4','h3-120.mp4')]
    for i in [78,137,179,211,285,400,555]:
        for c in caps:c.set(1,i)
        guide,h3=[c.read()[1] for c in caps]
        for im,label in [(h3,'H3')]+[(register(h3,guide,g),str(g))for g in (.32,.61,.86)]:
            out.append(tile(im[208:480,345:930],f'{i} / {label}'))
    grid(out,'calibration.jpg',4)
def export(gain):
    src,ref=[open120(O/f)for f in ('raw-120.mp4','print-120.mp4')]
    masks=np.load(Q/'masks.npy',mmap_mode='r')
    ropes=np.load(Q/'rope.npy',mmap_mode='r')
    cmd=['ffmpeg','-v','error','-y','-nostdin','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','120','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-threads','3','-bf','0','-crf','13','-video_track_timescale','24000','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-metadata','comment='+credit,'-movflags','+faststart',O/'h3-120.mp4']
    stats=[]
    with sp.Popen(cmd,stdin=sp.PIPE) as p:
        for i in range(690):
            ok,im=src.read();assert ok
            ok,guide=ref.read();assert ok
            obj,z,near=cv.split(masks[i])
            edge=cv.morphologyEx(obj,cv.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0
            conf=np.maximum(near*.95,ropes[i]*.99)/255.
            conf=np.maximum(conf,edge*.96)
            weight=cv.resize(cv.GaussianBlur(conf.astype('f'),(3,3),.55),(1344,624))
            aligned=register(im,guide,gain,weight)
            # Compensate green bias measured at the two adjoining H3 shots.
            aligned=cv.transform(aligned,np.float32([[1.004,0,0,2],[0,.963,0,1],[0,0,1.025,2]]))
            stats.append([i,cv.absdiff(im,guide).mean(),cv.absdiff(aligned,guide).mean(),cv.absdiff(aligned,im).mean()])
            p.stdin.write(aligned.tobytes())
        p.stdin.close();assert p.wait()==0
    np.savetxt(E/'correction.tsv',stats,fmt=['%d','%.4f','%.4f','%.4f'],delimiter='\t',header='frame\traw_to_guide\tfinal_to_guide\tfinal_to_raw')
    sp.run(['ffmpeg','-v','error','-nostdin','-y','-i',O/'h3-120.mp4','-c:v','copy','-bsf:v','setts=pts=5*PTS:dts=5*DTS:duration=5*DURATION,h264_metadata=tick_rate=48/1','-video_track_timescale','24000','-movflags','+faststart',O/'h3-slow.mp4'],check=True)
if __name__=='__main__':
    if '--preview'in sys.argv:preview()
    else:export(float(sys.argv[1]) if len(sys.argv)>1 else .86)

"""Retain full frame above identical moving crops. Compare five variants at one time."""
import cv2 as cv,numpy as np,sys,subprocess as sp,hashlib,json
from pathlib import Path
from observations import HERE,SRC,sha
cv.setNumThreads(1)
O=HERE/'outputs';E=HERE/'evidence'
def main(geo):
    groups=['source','exposure','material','angular','monotone']
    repeat='--repeat' in sys.argv
    if repeat:groups=['source','angular','monotone','centered','selective']
    final='--final' in sys.argv
    if final:groups=['source','angular','neutral','selective','tyre']
    caps=[cv.VideoCapture(str(SRC if n=='source' else O/(n+'-120.mp4')))for n in groups]
    streams=[]
    for fps,filename in [(24,'compare.mp4'),(30,'compare-slow.mp4')]:
        streams.append(sp.Popen(['ffmpeg','-v','error','-y','-nostdin','-f','rawvideo','-pix_fmt','bgr24','-s','1920x528','-r',str(fps),'-i','-','-threads','3','-c:v','libx264','-crf','15','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(O/(('final-' if final else 'repeat-' if repeat else '')+filename))],stdin=sp.PIPE))
    centers=[]
    for i in range(480):
        mask=np.load(geo/f'{i:03}.npz');h,w=mask['roi'].shape[:2]
        centers.append(mask['pos']+[w//2,h//2])
    track=cv.GaussianBlur(np.array(centers,dtype='f'),(1,19),4)
    for t in range(480):
        canvas=np.full((528,1920,3),(25,20,16),np.uint8)
        x=int(np.clip(track[t,0]-240,0,1344-480));y=int(np.clip(track[t,1]-159,0,624-318))
        for i,(n,v)in enumerate(zip(groups,caps)):
            ok,f=v.read();assert ok
            xx=384*i
            canvas[42:220,xx:xx+384]=cv.resize(f,(384,178),interpolation=cv.INTER_AREA)
            canvas[231:485,xx:xx+384]=cv.resize(f[y:y+318,x:x+480],(384,254),interpolation=cv.INTER_AREA)
            cv.putText(canvas,('0'+str(i)+'   '+n.upper()),(xx+17,28),cv.FONT_HERSHEY_DUPLEX,.63,(180,240,219)if i==(4 if repeat or final else 3) else (225,226,225),1,cv.LINE_AA)
            cv.putText(canvas,f'{t:03} / 480     {t/120:.3f} s',(xx+17,512),cv.FONT_HERSHEY_DUPLEX,.49,(165,177,184),1,cv.LINE_AA)
        if t in (18,88,164,249,405):
            cv.imwrite(str(E/(('final-' if final else 'repeat-' if repeat else '')+f'panel-{t:03}.jpg')),canvas)
        if t%5==0:streams[0].stdin.write(canvas.tobytes())
        streams[1].stdin.write(canvas.tobytes())
    for p in streams:p.stdin.close();assert p.wait()==0
    for v in caps:v.release()
    videos={}
    variants = ['exposure', 'material', 'angular', 'monotone']
    panels = ['compare']
    if repeat or final:
        variants += ['centered', 'selective']
        panels.append('repeat-compare')
    if final:
        variants += ['neutral', 'tyre']
        panels.append('final-compare')
    requested = [O/(name + suffix + '.mp4') for name in variants for suffix in ('', '-120', '-slow')]
    requested += [O/(name + suffix + '.mp4') for name in panels for suffix in ('', '-slow')]
    for f in sorted(requested):
        sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-threads','2','-i',str(f),'-f','null','-'],check=True)
        stream=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=r_frame_rate,nb_frames,width,height,duration','-of','json',str(f)]))['streams'][0]
        fps,count,seconds=(30,480,16)if f.stem.endswith('slow')else(120,480,4)if f.stem.endswith('120')else(24,96,4)
        assert stream['r_frame_rate']==f'{fps}/1' and int(stream['nb_frames'])==count and float(stream['duration'])==seconds
        videos[f.name]=dict(**stream,sha256=sha(f),size=f.stat().st_size)
    assert len(videos)==(30 if final else 22 if repeat else 14)
    (E/('final-delivery.json' if final else 'repeat-delivery.json' if repeat else 'delivery.json')).write_text(json.dumps(videos,indent=2)+'\n')
    print('verified full decode and stream dimensions',len(videos))
if __name__=='__main__':main(Path(sys.argv[1]))

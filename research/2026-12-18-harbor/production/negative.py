"""Write 24 fps prints of the same interval with source camera and sound; no retiming."""
from pathlib import Path
import hashlib,json,sys,subprocess as sp,cv2,numpy as np
cv2.setNumThreads(1)
H=Path(__file__).resolve().parents[1]
S=H.parent/'2026-12-17-switchyard'
W=H.parents[1]/'.runtime/harbor'
sys.path.insert(0,str(S/'stage'))
from stock import print_frame
O=H/'outputs';O.mkdir(exist_ok=True)
D=H/'evidence';D.mkdir(exist_ok=True)
def probe(out):
    data=json.loads(sp.check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=width,height,codec_type,nb_read_frames,duration,r_frame_rate,channels','-of','json',str(out)]))
    v,a=data['streams'];assert v['r_frame_rate']=='24/1' and a['channels']==2
    f=cv2.VideoCapture(str(out));samples=[]
    while True:
        ok,img=f.read()
        if not ok:break
        samples.append(hashlib.sha256(img.tobytes()).hexdigest())
    f.release();assert int(v['nb_read_frames'])==len(samples)
    data.update(sha256=hashlib.sha256(out.read_bytes()).hexdigest(),unique=len(set(samples)),adjacent_repeats=sum(x==y for x,y in zip(samples,samples[1:])))
    assert not data['adjacent_repeats'] and abs(float(v['duration'])-float(a['duration']))<.06
    (D/(out.stem+'.json')).write_text(json.dumps(data,indent=2)+'\n')
    print(out.name,data['unique'],flush=True)
def encode(name,views):
    dest=O/(name+'.mp4')
    raw=H.parent/'2026-12-18-atlas/outputs/base.mp4'
    height=588*len(views)
    proc=sp.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-video_size',f'1344x{height}','-framerate','24','-i','-','-i',str(raw),'-map','0:v','-map','1:a','-filter_threads','1','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-threads','3','-preset','fast','-crf','14','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:a','copy','-movflags','+faststart',str(dest)],stdin=sp.PIPE)
    orig=cv2.VideoCapture(str(raw))
    lut={}
    for i in range(1224,1320):
        stack=[]
        for v in views:
            if v=='base':
                ok,im=orig.read();assert ok
            else:
                p=W/v/f'{i:04}.jpg'
                image=cv2.imread(str(p));assert image is not None and image.shape==(588,1344,3),p
                im=print_frame(image,i)
                lut[str(p.relative_to(W))]=hashlib.sha256(p.read_bytes()).hexdigest()
            stack.append(im)
        proc.stdin.write(np.vstack(stack).tobytes())
    proc.stdin.close();assert proc.wait()==0
    orig.release();probe(dest)
    (D/(name+'-source.json')).write_text(json.dumps(lut,indent=1)+'\n')
if __name__=='__main__':
    for k in sys.argv[1:]:
        name,*views=k.split(':')
        encode(name,views or [name])

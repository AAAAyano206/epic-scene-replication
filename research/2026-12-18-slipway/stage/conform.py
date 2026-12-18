"""Replace exactly the three shots bounded by existing closed keyframes. No retime."""
from pathlib import Path
import subprocess as sp,json,hashlib,sys
import cv2 as cv,numpy as np
D=Path(__file__).resolve().parents[1];T=D.parents[1]/'.runtime/slipway';O=D/'outputs'
H=D.parent/'2026-12-18-harbor'
src=H/'outputs/harbor-print.mp4'
cv.setNumThreads(1)
def cmd(*args):sp.run(['ffmpeg','-nostdin','-y','-v','error',*map(str,args)],check=True)
def sha(f):
    with f.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()
def probe(p):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,avg_frame_rate,nb_frames,duration,start_time,channels','-of','json',str(p)]))['streams']
def encode(p,images,rate=24,crf=15,gop=240):
    args=['ffmpeg','-y','-nostdin','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s','1344x588','-r',str(rate),'-i','pipe:0','-filter_threads','1','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-crf',str(crf),'-g',str(gop),'-threads','3','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(p)]
    proc=sp.Popen(args,stdin=sp.PIPE)
    for im in images:
        assert im.shape==(588,1344,3)
        proc.stdin.write(im.tobytes())
    proc.stdin.close();assert proc.wait()==0
def headtail():
    cmd('-i',src,'-frames:v',6384,'-map','0:v:0','-c','copy','-an',T/'opening.mp4')
    cmd('-ss',286,'-i',src,'-map','0:v:0','-c','copy','-an',T/'outro.mp4')
    print([probe(T/x) for x in ['opening.mp4','outro.mp4']])
def finish(centre,target):
    assert int(probe(centre)[0]['nb_frames'])==480
    if not (T/'outro.mp4').exists():headtail()
    with (T/'edl.txt').open('w') as fp:
        for f,start,end in [(T/'opening.mp4',0,266),(centre,266,286),(T/'outro.mp4',286,300)]:
            fp.write("file '"+str(f.resolve())+"'\n")
            fp.write(f'outpoint {end-start}\nduration {end-start}\n')
    cmd('-f','concat','-safe','0','-i',T/'edl.txt','-i',src,'-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart','-metadata','title=双索·留一条路 | Slipway',target)
    print(probe(target))
def read(i):
    p=T/'finish'/f'{i}.jpg'
    a=cv.imread(str(p));assert a is not None,p
    return a
def main_shot():
    # Three consecutive real shutter samples for each 24Hz presentation frame.
    for i in range(6120,7680,5):
        a=read(i)
        if i==6120:yield a;continue
        b=read(i-1);c=read(i+1)
        yield cv.addWeighted(cv.addWeighted(b,.5,c,.5,0),.57,a,.43,0)
def release():
    from develop import develop
    def shots():
        yield from main_shot()
        for tag in ['settle-cut','brake-cut']:
            for i in range(1452,1536):
                a=cv.imread(str(T/tag/f'{i}.jpg'));assert a is not None,(tag,i)
                yield develop(a,i)
    encode(T/'reel.mp4',shots(),24,15,312)
    finish(T/'reel.mp4',O/'slipway.mp4')
def single():
    cmd('-i',T/'reel.mp4','-ss','266','-t','13','-i',T.parent/'harbor/editorial/premiere/feature.wav','-map','0:v:0','-map','1:a:0','-frames:v','312','-c:v','copy','-c:a','aac','-b:a','224k','-movflags','+faststart',O/'impact-action.mp4')
def wide():
    from develop import develop
    def views():
        for i in range(6720,7680,5):
            a=cv.imread(str(T/'wide'/f'{i}.jpg'));assert a is not None,i
            yield develop(a,i)
    encode(T/'long.mp4',views())
    cmd('-i',T/'long.mp4','-ss','271','-t','8','-i',T.parent/'harbor/editorial/premiere/feature.wav','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','224k','-movflags','+faststart',O/'longview.mp4')
def slow():
    encode(O/'impact-slow.mp4',(read(i)for i in range(6120,7680)),24,15,120)
    cmd('-i',O/'impact-slow.mp4','-c','copy','-bsf:v','h264_metadata=tick_rate=240/1:fixed_frame_rate_flag=0,setts=pts=PTS/5:dts=DTS/5:duration=128','-r','120','-video_track_timescale','15360',T/'120hz.mp4')
    cmd('-i',T/'120hz.mp4','-ss','266','-t','13','-i',T.parent/'harbor/editorial/premiere/feature.wav','-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','224k','-movflags','+faststart',O/'impact-120.mp4')
    print(probe(O/'impact-120.mp4'))
def check():
    f=O/'slipway.mp4'
    def frames(p):
        cap=cv.VideoCapture(str(p));hashes=[]
        while True:
            ok,a=cap.read()
            if not ok:break
            hashes.append(hashlib.sha256(a).digest())
        return hashes
    old=frames(src);new=frames(f)
    assert len(new)==len(old)==len(set(new))==7200
    changes=[k for k,(a,b) in enumerate(zip(old,new)) if a!=b]
    assert changes==list(range(6384,6864)),(len(changes),changes[:5],changes[-5:])
    def digest(p,b='a'):
        return sp.check_output(['ffmpeg','-v','error','-threads','2','-i',str(p),'-map','0:'+b,'-f','hash','-hash','sha256','-']).decode().strip()
    assert digest(src)==digest(f)
    seq=frames(O/'impact-120.mp4')
    assert len(seq)==len(set(seq))==1560 and seq==frames(O/'impact-slow.mp4')
    assert frames(O/'impact-action.mp4')==new[6384:6696]
    assert len(set(frames(O/'longview.mp4')))==192
    time=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','packet=pts','-of','json',str(f)]))['packets']
    assert sorted(int(row['pts']) for row in time)==list(range(0,7200*512,512))
    report=dict(unchanged_frames=6720,changed_frames=480,range_inclusive=[6384,6863],identical_audio=digest(f),pts_ok=True,decoded_slow_matches_120=len(seq),unique_frames=7200,
        media={p.name:dict(streams=probe(p),sha256=sha(p))for p in O.glob('*.mp4')})
    (D/'evidence/conform.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS 7200 frames, 480 changed, same audio, identical 1560-frame slow motion')
if __name__=='__main__':
    for opt in sys.argv[1:]:
        {'headtail':headtail,'single':single,'wide':wide,'release':release,'slow':slow,'check':check}[opt]()

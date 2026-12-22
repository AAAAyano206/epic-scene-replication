"""Play each candidate full width in its own frame rate, then join at 120 Hz timebase via VFR."""
from compare import base,keys,paths,headers,sample,rates,W,H,outputs,cv,sp,np
from pathlib import Path
import tempfile
with tempfile.TemporaryDirectory() as d:
    manifest=Path(d)/'cut.txt'
    with manifest.open('w') as order:
        for key,header,fps in zip(keys,headers(),rates):
            part=Path(d)/(key+'.mp4')
            print('file',part.name,file=order)
            capture=[cv.VideoCapture(str(paths[key])),None]
            enc=sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24',
                '-s',f'{W}x{H+48}','-r',str(fps),'-i','-','-an','-c:v','libx264','-threads','2',
                '-preset','fast','-crf','14','-bf','0','-video_track_timescale','12000',
                '-pix_fmt','yuv420p',str(part)],stdin=sp.PIPE)
            for n in range(4*fps):
                image=np.vstack([header,sample(capture,n)])
                cv.putText(image,f'{n/fps:.3f}s   F{n:03d}',(W-224,32),cv.FONT_HERSHEY_SIMPLEX,.63,(197,207,214),1,cv.LINE_AA)
                enc.stdin.write(image.tobytes())
            capture[0].release()
            enc.stdin.close()
            assert enc.wait()==0
    sp.run(['ffmpeg','-v','error','-nostdin','-y','-f','concat','-i',str(manifest),'-c','copy',
            '-movflags','+faststart',str(outputs/'singles.mp4')],check=True)

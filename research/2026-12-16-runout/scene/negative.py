"""One shared 120 Hz clock. RGB, depth and forward correspondences are rendered together."""
import os,sys,subprocess as sp,math
from pathlib import Path
import numpy as np
import cv2 as cv
cv.setNumThreads(1)
ROOT=Path(__file__).resolve().parents[1]
N=2150
FF=os.environ.get('FFMPEG','ffmpeg')
def halton(index,base):
    x=0.;f=1.
    while index:
        f/=base
        x+=f*(index%base)
        index//=base
    return .5-x
def offset(i):
    return halton(i%32+1,2),halton(i%32+1,3)
def filmout(name,w,h,fps,quality='16',threads=3):
    f=[FF,'-nostdin','-v','error','-filter_threads','1','-y','-f','rawvideo','-s',f'{w}x{h}','-pix_fmt','rgb24','-r',str(fps),'-i','-','-an',
       '-vf','scale=out_color_matrix=bt709','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-pix_fmt','yuv420p',
       '-c:v','libx264','-crf',quality,'-threads',str(threads),'-preset','veryfast','-movflags','+faststart',name]
    return sp.Popen(f,stdin=sp.PIPE)
class Temporal:
    def __init__(self,shape,stage,n,gpu):
        self.path=stage
        stage.mkdir(exist_ok=True,parents=True)
        sx,sy=shape
        (stage/'frames.txt').write_text(''.join(f'{i:04} {offset(i)[0]:.9f} {offset(i)[1]:.9f} {int(i==0)}\n' for i in range(n)))
        self.sink,self.fd=os.pipe()
        self.data=os.fdopen(self.sink,'rb')
        self.log=(stage/'engine.log').open('w')
        self.proc=sp.Popen(['./runout','run',str(gpu),str(sx),str(sy),'1920','900',str(stage)],env=dict(os.environ,OUTPUT_FD=str(self.fd),INPUT_HEIGHT=str(sy)),stdin=sp.PIPE,pass_fds=(self.fd,),stdout=self.log,stderr=sp.STDOUT)
        os.close(self.fd)
        self.count=n
        self.high=filmout(stage/'native.mp4',1920,900,120,'15')
        self.normal=filmout(stage/'exposure.mp4',1920,900,24,'14')
        self.accum=None
    def send(self,i,planes):
        for p in planes:
            self.proc.stdin.write(p)
        self.proc.stdin.flush()
        raw=self.data.read(1920*900*3)
        assert len(raw)==1920*900*3, (len(raw),i)
        self.high.stdin.write(raw)
        rgb=np.frombuffer(raw,dtype='u1').reshape(900,1920,3)
        # Trapezoidal shutter over 2.6 sample intervals (about 187 degrees).
        # Center the shutter two 120 Hz ticks after the beginning of each cinema frame.
        if i%5==1:
            self.first=rgb
        if i%5==2:
            self.centre=rgb
        if i%5==3:
            edges=cv.addWeighted(self.first,.5,rgb,.5,0.)
            self.normal.stdin.write(cv.addWeighted(self.centre,.4,edges,.6,0.).data)
        return rgb
    def finish(self):
        self.proc.stdin.close()
        self.data.close()
        result=self.proc.wait()
        self.log.close()
        for p in [self.high,self.normal]:
            p.stdin.close()
            assert p.wait()==0
        assert result==0
        rows=[line for line in (self.path/'engine.log').read_text(errors='ignore').splitlines() if line.startswith(('device['+str(os.environ.get('NGX_GPU',7))+']','dlss_available=','feature_create_result=','frame='))]
        assert sum('ngx=0x1' in l for l in rows)==self.count
        (self.path/'engine.txt').write_text('\n'.join(rows)+'\n')
    def abort(self):
        for p in (self.proc,self.high,self.normal):
            if p.poll() is None:p.terminate()
            p.wait()
if __name__=='__main__':
    p=Temporal((1280,600),Path('test'),10,7)
    try:
        for i in range(10):
            color=np.ones((600,1280,4),'f2')
            color[:,:,:3]=np.array([.21,.34,.56])
            color[200:400,100+i*10:350+i*10,:3]=[.72,.23,.44]
            print(i,p.send(i,[color.tobytes(),np.full((600,1280),.55,'f').tobytes(),np.zeros((600,1280,2),'f2').tobytes()]).mean(),flush=True)
        p.finish()
    finally:p.abort()

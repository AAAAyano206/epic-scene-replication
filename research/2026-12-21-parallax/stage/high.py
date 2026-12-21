"""Uncut overhead verification view, same times and world poses as the tracking camera."""
from shoot import *
def high(w):
 pos=w['pos']
 # Travel across the frame. Preserve a tight initial view, pulling back
 # continuously as the wreck decelerates and the towing convoy draws away.
 front=np.max(pos[:,:2,1],axis=1)+3.2
 rear=np.minimum(pos[:,2,1]-2.4,pos[:,3,1]-3.1)
 mid=.5*(front+rear)
 a=dolly(np.column_stack((1.50+1.37*smooth((np.arange(len(mid))-55)/200.),mid,np.full_like(mid,.53))),32)
 distance=dolly(np.column_stack((front-rear,mid,mid)),35)[:,0]
 z=np.sqrt((distance*.91)**2+16.5**2)
 eye=a+np.column_stack((9.6+.08*z,-.025*z,z))
 w['camvel']=np.gradient(eye,axis=0)*120
 return eye,a,np.full_like(mid,27.)
def go():
 start=time.monotonic()
 w,e=setup()
 s=Scene(2016,936);s.trace=True;cam=high(w)
 n=690
 variant='high';extra={}
 if '--slack' in sys.argv:
  from slack import recover
  variant='slack';extra=recover(w);s.radius=.032
  sys.argv.remove('--slack')
 seq=range(n)
 if len(sys.argv)>1:
  seq=[int(a) for a in sys.argv[1:]]
  grid=[cv.resize(im,(396,184),interpolation=cv.INTER_AREA)for im in frames(s,w,e,seq,cam)]
  cv.imwrite(str(Q/'high.jpg'),np.vstack([np.hstack(grid[i:i+2]) for i in range(0,len(grid),2)]))
  return
 opts=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-threads','3','-preset','fast','-crf','15','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-movflags','+faststart',O/(variant+'.mp4')]
 with sp.Popen(opts,stdin=sp.PIPE)as proc:
  for i,im in enumerate(frames(s,w,e,seq,cam)):proc.stdin.write(im.tobytes())
  proc.stdin.close();assert proc.wait()==0
 (E/(variant+'.json')).write_text(json.dumps(dict(**extra,frames=n,render_seconds=round(time.monotonic()-start,2),world_sha256=hashlib.sha256((REC/'solve/world.npz').read_bytes()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':go()

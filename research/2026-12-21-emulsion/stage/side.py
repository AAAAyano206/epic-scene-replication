"""Independent curb camera on the same simulation, never cut into the tracking take."""
from shoot import *
def side(w):
 p=dolly(w['pos'][:,3],22)
 p[:,2]=.84
 eye=p.copy();eye[:,0]=12.82;eye[:,1]+=1.86;eye[:,2]=.83
 k=np.linalg.norm(eye-p,axis=1)
 w['camvel']=np.gradient(eye,axis=0)*120
 return eye,p,4.78*k
def go():
 start=time.monotonic()
 w,e=setup()
 s=Scene(2016,936);cam=side(w)
 n=len(w['pos']) if len(sys.argv)>1 else json.loads((E/'render.json').read_text())['frames']
 seq=range(n)
 if len(sys.argv)>1:
  seq=[int(a) for a in sys.argv[1:]]
  grid=[cv.resize(im,(396,184),interpolation=cv.INTER_AREA)for im in frames(s,w,e,seq,cam)]
  cv.imwrite(str(Q/'angles.jpg'),np.vstack([np.hstack(grid[i:i+2]) for i in range(0,len(grid),2)]))
  return
 opts=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-threads','3','-preset','fast','-crf','15','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-movflags','+faststart',O/'side.mp4']
 with sp.Popen(opts,stdin=sp.PIPE)as proc:
  for i,im in enumerate(frames(s,w,e,seq,cam)):proc.stdin.write(im.tobytes())
  proc.stdin.close();assert proc.wait()==0
 (E/'side.json').write_text(json.dumps(dict(frames=n,render_seconds=round(time.monotonic()-start,2),world_sha256=hashlib.sha256((REC/'solve/world.npz').read_bytes()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':go()

"""Reassemble window-centres into one unique 120 Hz sample per simulation time."""
from picture import *
from audit import tile,grid
cv.setNumThreads(1)
credit='3D environment adapted from City of Helsinki, Helsinki 3D+ 2017, CC BY 4.0, https://creativecommons.org/licenses/by/4.0/ . Resampled and projected as Gaussian splats, composited and redrawn.'
def choices():
 manifest=json.loads((D/'prompts/segments.json').read_text())
 for n in range(5):
  if (D/f'takes/lock{n+1}.mp4').is_file():manifest[n]['name']=f'lock{n+1}'
 return manifest
def shots(segments):
 for k,s in enumerate(segments):
  begin=s['first']
  cap=capture(D/'takes'/(s['name']+'.mp4'))
  assert int(cap.get(7))==158
  lo=0 if not k else 12; hi=158 if k==4 else 145
  for local in range(158):
   ok,img=cap.read();assert ok
   if lo<=local<hi:
    assert img.shape==(768,1344,3)
    yield begin+local,s['name'],local,img[72:696].copy()
  cap.release()
def main():
 seg=choices()
 assert [s['first']for s in seg]==[0,133,266,399,532]
 cmd=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','120','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-threads','3','-preset','fast','-crf','14','-bf','0','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-video_track_timescale','24000','-metadata','comment='+credit,'-movflags','+faststart',O/'impact-120.mp4']
 guide=cv.VideoCapture(str(O/'guide-120.mp4'),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 out=[];tiles=[];joins=[145,278,411,544]
 with sp.Popen(cmd,stdin=sp.PIPE)as p:
  for count,(i,name,local,frame)in enumerate(shots(seg)):
   assert i==count
   ok,projected=guide.read();assert ok
   a,b=[cv.resize(cv.cvtColor(z,cv.COLOR_BGR2GRAY),(448,208),interpolation=cv.INTER_AREA)for z in (frame,projected)]
   change=lambda x,y:round(cv.absdiff(x,y).mean(),4)
   out.append([i,name,local,change(a,b),change(a,old)if i else 0,change(b,ref)if i else 0])
   if any(abs(i-j)<=2 for j in joins):tiles.append(tile(frame,f'{i} / {name}'))
   old,ref=a,b
   p.stdin.write(frame.tobytes())
  p.stdin.close();assert p.wait()==0
 assert len(out)==690 and not guide.read()[0]
 grid(tiles,'joins.jpg',5)
 (E/'frame-map.tsv').write_text('frame\twindow\tlocal\tguide_mae\tvideo_delta\tguide_delta\n'+''.join('\t'.join(map(str,row))+'\n'for row in out))
 sp.run(['ffmpeg','-v','error','-nostdin','-y','-i',O/'impact-120.mp4','-c:v','copy','-bsf:v','setts=pts=5*PTS:dts=5*DTS:duration=5*DURATION,h264_metadata=tick_rate=48/1','-video_track_timescale','24000','-movflags','+faststart',O/'slow.mp4'],check=True)
 print('handoffs',[out[j] for j in joins])
if __name__=='__main__':main()

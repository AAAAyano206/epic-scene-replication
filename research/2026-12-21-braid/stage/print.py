"""Re-render the selected facade and physically anchored restyle in a single spatial pass."""
from shoot import *
def main():
 os.environ['BRAID_PRINT']='1'
 os.environ['BRAID_PLATES']=str(Q/'quay/frames')
 w,e=setup();s=Scene(2016,936);s.has_bank=True;cam=rail(w,e)
 n=690;start=time.monotonic()
 cmd=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-r','120','-s','1344x624','-i','-','-filter_threads','1','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-crf','12','-threads','3','-bf','0','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-metadata','comment=City of Helsinki Helsinki 3D+ 2017 CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ Derived environment.','-movflags','+faststart',O/'print-120.mp4']
 with sp.Popen(cmd,stdin=sp.PIPE)as sink:
  for i,pic in enumerate(frames(s,w,e,range(n),cam)):
   sink.stdin.write(pic.tobytes())
   if i in (0,145,201,560):cv.imwrite(str(Q/f'print-{i}.jpg'),pic)
  sink.stdin.close();assert sink.wait()==0
 print('print',round(time.monotonic()-start,2))
if __name__=='__main__':main()

"""Use the new shell in every shot featuring pursuit. Opening minute has no police car."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parents[1];sys.path.insert(0,str(D/'edit'))
import verify
from build import *
import cv2 as cv, numpy as np
T=D/'taurus'
def assemble():
 logs=[];first=0
 for key in ('r-quay','v-chase','v-bends','v-viaduct','v-funnel','v-impact','v-bridge'):
  info=json.loads((Q/'logs'/f'{key}-print.json').read_text())
  assert info['first']==first and info['fps']==120 and info['scene_samples']==info['frames']==info['end']-first
  for suffix,field in [('native','native_sha256'),('base','film_sha256')]:
   assert sha(Q/'outputs'/(key+'-'+suffix+'.mp4'))==info[field]
  logs.append(info);first=info['end']
 assert first==36000
 assert sha(O/'taurus-physics.mp4')==logs[-2]['sha256']
 (T/'renders.json').write_text(json.dumps(logs,indent=1)+'\n')
 for suffix,filename,tick in [('base','taurus.mp4',1000),('native','taurus-120.mp4',200)]:
  table=Q/('taurus-'+suffix+'.txt')
  table.write_text(''.join("file 'outputs/"+log['name']+'-'+suffix+".mp4'\n"for log in logs))
  write(filename,['-f','concat','-safe','0','-i',table,'-i',Q/'sound/mix.wav'],'双索 · 河口 / Taurus '+str(24000//tick)+' fps','-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','256k','-bsf:v',f'setts=pts=N*{tick}:dts=N*{tick}:duration={tick}')
 impact=Q/'outputs/v-impact-native.mp4'
 write('taurus-impact.mp4',['-i',impact],'双索 · 河口 / Taurus 碰撞','-an')
 write('taurus-slow.mp4',['-i',impact],'双索 · 河口 / Taurus 五倍慢放','-an','-bsf:v','setts=pts=5*PTS:dts=5*DTS:duration=5*DURATION,h264_metadata=tick_rate=48/1')
 motion=np.loadtxt(T/'motion.tsv');n,close,err=motion.sum(0)
 print('render',sum(x['elapsed'] for x in logs[1:]),'post',sum(x['seconds']for x in logs[1:]),'patches',n,'within 4px',close/n,'mean',err/n,flush=True)
def review():
 records=[];h={}
 for name,n,hz in [('taurus-impact',690,120),('taurus-slow',690,24),('taurus-physics',690,120),('taurus',7200,24),('taurus-120',36000,120)]:
  v,h[name]=verify.check(name+'.mp4',n,hz,n>=7200);records.append(v)
 assert h['taurus-120'][32165:32855]==h['taurus-impact']==h['taurus-slow']
 (T/'delivery.json').write_text(json.dumps(dict(media=records,first_native=32165,impact_equal_decoded=690,hash='adler32 of decoded YUV'),indent=2)+'\n')
 verify.sheet('taurus.mp4',T)
def side_by_side():
 from retakes import grid
 grid([[(O/'impact-120.mp4',k),(O/'taurus-impact.mp4',k)]for k in [0,72,124,177,203,345,555,689]],'taurus-roll.jpg',594)
 # Both sides have the same 690 samples. No time interpolation.
 sp.run(['ffmpeg','-y','-v','error','-threads','2','-i',str(O/'slow.mp4'),'-threads','2','-i',str(O/'taurus-slow.mp4'),'-filter_complex','[0]scale=896:416[a];[1]scale=896:416[b];[a][b]hstack','-threads','3','-c:v','libx264','-crf','15','-metadata','comment='+credit,'-movflags','+faststart',str(O/'taurus-compare.mp4')],check=True)
 cap=cv.VideoCapture(str(O/'taurus-compare.mp4'))
 assert cap.get(cv.CAP_PROP_FRAME_COUNT)==690 and cap.get(cv.CAP_PROP_FPS)==24
 cap.release()
if __name__=='__main__':assemble();side_by_side();review()

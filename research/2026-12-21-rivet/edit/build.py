"""Join exact exposure indices. No re-encode during editing, no copied previous title."""
from pathlib import Path
import hashlib, subprocess as sp, json, sys
D=Path(__file__).resolve().parents[1];Q=D.parents[1]/'.runtime/rivet'
O=D/'outputs';E=D/'evidence'
sys.path.insert(0,str(D/'stage'))
from production import credit
def sha(f):
 with f.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def write(name,inputs,title,*flags):
 sp.run(['ffmpeg','-nostdin','-loglevel','error','-y',*map(str,inputs),'-map_metadata','-1','-metadata','title='+title,'-metadata','comment='+credit,'-video_track_timescale','24000','-movflags','+faststart','-c:v','copy',*flags,str(O/name)],check=True)
def reels():
 start=0;logs=[]
 for key in ['r-quay','r-chase','r-bends','r-viaduct','join','impact','r-bridge']:
  info=json.loads((Q/'logs'/f'{key}-print.json').read_text())
  assert info['first']==start and info['fps']==120 and info['frames']==info['scene_samples']==info['end']-start
  logs.append(info);start=info['end']
  for s,field in [('base','film_sha256'),('native','native_sha256')]:
   assert sha(Q/'outputs'/f'{key}-{s}.mp4')==info[field],key
 assert start==36000
 (E/'renders.json').write_text(json.dumps(logs,indent=1)+'\n')
 return logs
def main():
 logs=reels()
 for s,dest,step in [('base','rivet.mp4',1000),('native','rivet-120.mp4',200)]:
  table=Q/(s+'.txt')
  table.write_text(''.join("file 'outputs/"+log['name']+'-'+s+".mp4'\n" for log in logs))
  write(dest,['-f','concat','-safe','0','-i',table,'-i',Q/'sound/mix.wav'],'双索 · 河口 / '+str(24000//step)+' fps','-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','256k','-bsf:v',f'setts=pts=N*{step}:dts=N*{step}:duration={step}')
 impact=Q/'outputs/impact-native.mp4'
 write('impact-120.mp4',['-i',impact],'双索 · 河口 / 撞击长镜头','-an')
 write('slow.mp4',['-i',impact],'双索 · 河口 / 五倍慢放','-an','-bsf:v','setts=pts=5*PTS:dts=5*DTS:duration=5*DURATION,h264_metadata=tick_rate=48/1')
if __name__=='__main__':main()

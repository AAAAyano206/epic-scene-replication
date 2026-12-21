"""Hash the same YUV exposure range in three independently decoded files."""
from pathlib import Path
import json,subprocess as sp
T=Path(__file__).resolve().parent;O=T.parent/'outputs'
def digest(f,args):
 cmd=['ffmpeg','-v','error','-xerror','-nostdin','-threads','2',*args,'-i',str(O/f),'-map','0:v:0','-frames:v','690','-fps_mode','passthrough','-c:v','rawvideo','-threads','1','-f','hash','-hash','sha256','-']
 return sp.check_output(cmd).decode().strip()
def check():
 # Index 32165, first exposure in the new IDR. Seek just before the exact PTS.
 results={k:digest(k,(['-ss','268.041666'] if k=='taurus-120.mp4' else [])) for k in ['taurus-120.mp4','taurus-impact.mp4','taurus-slow.mp4']}
 print(results)
 assert len(set(results.values()))==1
 (T/'picture-lock.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':check()

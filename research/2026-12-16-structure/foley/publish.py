"""Replace only the soundtrack in three releases and the frame-matched action excerpt."""
from pathlib import Path
import subprocess as sp,hashlib,json
p=Path(__file__).resolve().parent;d=p.parent/'outputs'
def sha(f):
 with f.open('rb')as src:return hashlib.file_digest(src,'sha256').hexdigest()
file=p/'program.m4a';assert sha(file)==json.loads((p/'stats.json').read_text())['aac']['sha256']
ff=['ffmpeg','-nostdin','-v','error','-xerror','-y','-threads','1','-filter_threads','1']
for before,after in [('collision','impact-sound'),('quay-watch','film-watch'),('quay-screen','film-screen'),('quay','film')]:
 a=d/(before+'.mp4');b=d/(after+'.mp4')
 cmd=ff+['-i',str(a),'-i',str(file),'-map','0:v:0','-map','1:a:0','-c:v','copy']
 if before=='collision':
  cmd+=['-af','atrim=start_sample=9520000:end_sample=10064000,asetpts=PTS-STARTPTS','-c:a','aac','-b:a','224k']
 else:cmd+=['-c:a','copy']
 sp.run(cmd+['-movflags','+faststart',str(b)],check=True)
 print(b.name,b.stat().st_size,flush=True)

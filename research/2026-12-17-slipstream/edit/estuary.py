"""Keep the wide view on the actual real-time sound, 430 video samples and 860,000 PCM samples."""
import subprocess as sp
from review import sheet,base as r
sp.run(['ffmpeg','-y','-nostdin','-v','error','-i',r/'screen/estuary.mp4','-i',r/'sound/program.m4a',
        '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','224k',
        '-af','atrim=start_sample=9204000:end_sample=10064000,asetpts=PTS-STARTPTS,afade=in:d=.05,afade=out:st=17.776667:d=.14'.replace('d=.','d=0.'),
        '-movflags','+faststart',r/'outputs/estuary.mp4'],check=True)
sheet(r/'outputs/estuary.mp4',[0,42,92,137,177,212,231,252,277,306,374,429],470,3,r/'evidence/estuary.jpg')

"""9 s inspection. 216 unique images and the corresponding 432,000 audio samples."""
from pathlib import Path
import subprocess as sp
from review import sheet
b=Path(__file__).resolve().parents[1]
sp.run(['ffmpeg','-v','error','-nostdin','-y','-i',b/'screen/window.mp4','-i',b/'sound/slow.m4a',
        '-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','220k',
        '-af','atrim=start_sample=2124000:end_sample=2556000,asetpts=PTS-STARTPTS,afade=in:d=0.055,afade=out:st=8.89:d=0.11',
        '-movflags','+faststart',b/'outputs/window.mp4'],check=True)
sheet(b/'outputs/window.mp4',[0,32,47,55,62,67,78,82,108,131,176,215],476,3,b/'evidence/window.jpg')

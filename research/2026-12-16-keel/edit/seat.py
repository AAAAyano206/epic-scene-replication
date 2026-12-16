"""Synchronise both inspection rigs to the same 2,000 decoded samples per frame."""
from pathlib import Path
import subprocess as sp
from review import sheet
b=Path(__file__).resolve().parents[1]
for name,a,z in [('seat',42,330),('frame',1080,1560)]:
    src=b/f'screen/{name}.mp4'
    out=b/f'outputs/{name}.mp4'
    sp.run(['ffmpeg','-v','error','-nostdin','-y','-i',src,'-i',b/'sound/slow.m4a',
            '-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','226k',
            '-af',f'atrim=start_sample={a*2000}:end_sample={z*2000},asetpts=PTS-STARTPTS,afade=in:d=0.055,afade=out:st={(z-a)/24-.11}:d=0.11',
            '-movflags','+faststart',out],check=True)
    sheet(out,([0,36,62,76,90,113,137,156,178,219,255,287] if name=='seat' else [0,40,75,115,130,164,203,214,234,292,355,479]),464,3,b/f'evidence/{name}.jpg')

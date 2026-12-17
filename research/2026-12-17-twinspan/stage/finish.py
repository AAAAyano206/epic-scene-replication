"""Reel assembly. Input is consecutively numbered Blender renders, no retiming."""
from pathlib import Path
import sys,subprocess as sp
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs';OUT.mkdir(exist_ok=True)
D=Path(sys.argv[1])
notice=('Twinspan. Original production. 2025 Mercedes-Benz G-Class AMG G 63 by Ddiaz Design, '
        'rescaled, repainted, rigged and animated. https://sketchfab.com/3d-models/2025-mercedes-benz-g-class-amg-g-63-f583b5bfc17346c08573dc4f1edebefe '
        'CC BY-NC-SA 4.0 https://creativecommons.org/licenses/by-nc-sa/4.0/ | CC0 Tevy Motors, Poly Haven, 100 CC0 SFX.')
def ff(*args):
    sp.run(['ffmpeg','-nostdin','-y','-loglevel','error','-threads','3','-filter_threads','2',*map(str,args)],check=True)
def frames(name,number,count):
    here=D/name
    for i in range(number,number+count):
        assert (here/f'{i:04d}.jpg').stat().st_size>5000,i
    return ['-framerate','24','-start_number',str(number),'-i',here/'%04d.jpg']

def h264(crf,title):
    return ['-pix_fmt','yuv420p','-c:v','libx264','-preset','fast','-threads','4','-crf',crf,
          '-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart',
          '-metadata','title='+title,'-metadata','comment='+notice]

grade=('scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p,'
       'eq=contrast=1.035:saturation=0.91:brightness=0.005:gamma=1.04,'
       'unsharp=5:5:0.16:5:5:0')
def main():
    ff(*frames('joined',0,1536),'-i',ROOT/'sound/outputs/mix.wav',
       '-vf',grade,'-map','0:v:0','-map','1:a:0','-t','64',*h264(16,'Twinspan | One Continuous Take'),
       '-c:a','aac','-b:a','256k',OUT/'twinspan.mp4')
    ff('-i',OUT/'twinspan.mp4','-vf','scale=960:420:flags=lanczos',*h264(19,'Twinspan | Screening Copy'),
       '-c:a','aac','-b:a','160k',OUT/'screen.mp4')

def playback():
    # Separate evidence reels, shot directly at 120 fps, displayed at 24 fps.
    # Sound is pitched down from the two matching windows with 60 ms edge fades.
    for source,start,n,out,title in [('detail',2280,216,'detail','Contact'),('sweep',6204,312,'sweep','Crossing'),('corner',6252,216,'corner','Intercept')]:
        if len(sys.argv)>2 and 'corner' in sys.argv[2:] and source!='corner':continue
        seconds=n/24
        ff(*frames(source,start,n),'-ss',start/120,'-t',n/120,'-i',ROOT/'sound/outputs/mix.wav',
            '-vf',grade,'-af',f'asetrate=9600,aresample=48000,highpass=f=33,afade=in:st=0:d=0.06,afade=out:st={seconds-.14}:d=0.14',
            '-t',seconds,*h264(16,'Twinspan | '+title+' | 120 fps at 24 fps'),'-c:a','aac','-b:a','192k',OUT/(out+'.mp4'))

if __name__=='__main__':
    if 'corner' in sys.argv[2:] or 'slow' in sys.argv[2:] or len(sys.argv)==2:playback()
    if 'main' in sys.argv[2:] or len(sys.argv)==2:main()

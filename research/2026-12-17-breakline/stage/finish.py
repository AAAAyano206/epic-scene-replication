"""Reel assembly. Input is consecutively numbered Blender renders, no retiming."""
from pathlib import Path
import sys,subprocess as sp
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs';OUT.mkdir(exist_ok=True)
D=Path(sys.argv[1])
notice=('Breakline. Original production. 2025 Mercedes-Benz G-Class AMG G 63 by Ddiaz Design, '
        'rescaled, repainted, rigged and animated. https://sketchfab.com/3d-models/2025-mercedes-benz-g-class-amg-g-63-f583b5bfc17346c08573dc4f1edebefe '
        'CC BY-NC-SA 4.0 https://creativecommons.org/licenses/by-nc-sa/4.0/ | CC0 Tevy Motors, Poly Haven, 100 CC0 SFX. City of Helsinki Helsinki 3D+ 2017 mesh, PandaSet sequences 019/024 converted to Gaussian layers. CC BY 4.0. https://creativecommons.org/licenses/by/4.0/')
def ff(*args):
    sp.run(['ffmpeg','-nostdin','-y','-loglevel','error','-threads','3','-filter_threads','2','-filter_complex_threads','2',*map(str,args)],check=True)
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
       'eq=contrast=1.04:saturation=.93:brightness=-.005:gamma=1.015,'
       'unsharp=5:5:0.16:5:5:0')
mix=ROOT/'sound/outputs/mix.wav'
def main(src,out,title):
    ff(*frames(src,0,1536),'-i',mix,
       '-vf',grade,'-map','0:v:0','-map','1:a:0','-t','64',*h264(16,'Breakline | '+title),
       '-c:a','aac','-b:a','256k',OUT/(out+'.mp4'))
def playback():
    # Capture times 52.300..55.050 and 59.500..63.700, end exclusive.
    # Separate temporal histories. Preserve one exposure per displayed frame.
    chains=[]
    for j,n in enumerate([330,504]):
        chains.append(f'[{j}:v]'+grade.replace('scale=', 'scale=1920:840:flags=lanczos:')+
                      f',setsar=1,setpts=PTS-STARTPTS[v{j}]')
        chains.append(f'[{j+2}:a]asetrate=9600,aresample=48000,highpass=f=61,equalizer=f=680:t=q:w=1.2:g=2.8,volume=1.6dB,alimiter=limit=0.91:level=0:latency=1,'+
                      f'afade=in:st=0:d=0.06,afade=out:st={n/24-.14}:d=0.14,asetpts=PTS-STARTPTS[a{j}]')
    chains+=['[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]']
    ff(*frames('resolvejpg',6276,330),*frames('roll',7140,504),
       '-ss','52.3','-t','2.75','-i',mix,'-ss','59.5','-t','4.2','-i',mix,
       '-filter_complex',';'.join(chains),'-map','[v]','-map','[a]','-fps_mode','passthrough',
       '-enc_time_base:v','1:24',*h264(16,'Breakline | Two impacts | 120 fps at 24 fps'),
       '-c:a','aac','-b:a','192k',OUT/'crash.mp4')

if __name__=='__main__':
    tasks=sys.argv[2:] or ['master','main','slow']
    if 'master' in tasks:main('joined','master','One continuous camera')
    if 'main' in tasks:
        main('feature','breakline','Two cables')
        ff('-i',OUT/'breakline.mp4','-vf','scale=960:420:flags=lanczos',*h264(19,'Breakline | Screening copy'),
           '-c:a','aac','-b:a','160k',OUT/'screen.mp4')
    if 'slow' in tasks:playback()

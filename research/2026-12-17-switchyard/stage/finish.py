"""Reel assembly. Input is consecutively numbered Blender renders, no retiming."""
from pathlib import Path
import sys,subprocess as sp
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs';OUT.mkdir(exist_ok=True)
D=Path(sys.argv[1])
notice=('Switchyard. Original production. 2025 Mercedes-Benz G-Class AMG G 63 by Ddiaz Design, '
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

grade='scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p,setsar=1'
mix=ROOT/'sound/outputs/mix.wav'
def main(src,out,title):
    ff(*frames(src,0,1536),'-i',mix,
       '-vf',grade,'-map','0:v:0','-map','1:a:0','-t','64',*h264(16,'Switchyard | '+title),
       '-c:a','aac','-b:a','256k',OUT/(out+'.mp4'))
def witness():
    ff(*frames('witnessgrade',1212,120),'-ss','50.5','-i',mix,
       '-vf',grade,'-af','afade=in:d=0.05,afade=out:st=4.9:d=0.10',
       '-map','0:v:0','-map','1:a:0','-t','5',*h264(15,'Switchyard | Low arm, real time'),
       '-c:a','aac','-b:a','224k',OUT/'witness.mp4')
def details():
    ff(*frames('details',6220,360),'-ss',str((6220-6098)/24),'-i',ROOT/'sound/outputs/crash.wav',
       '-vf',grade,'-af','afade=in:d=0.06,afade=out:st=14.85:d=0.15',
       '-map','0:v:0','-map','1:a:0','-t','15',*h264(15,'Switchyard | Collision details | 1:1 crop'),
       '-c:a','aac','-b:a','224k',OUT/'detail.mp4')
def playback():
    ff(*frames('slowgrade',6098,557),'-i',ROOT/'sound/outputs/crash.wav',
       '-vf',grade,'-map','0:v:0','-map','1:a:0','-t','23.2083333333',
       *h264(15,'Switchyard | Two consecutive impacts | 120 fps at 24 fps'),
       '-c:a','aac','-b:a','224k',OUT/'crash.mp4')

if __name__=='__main__':
    tasks=sys.argv[2:] or ['master','main','slow']
    if 'master' in tasks:main('joined','master','One continuous camera')
    if 'main' in tasks:
        main('feature','switchyard','Two cables')
        ff('-i',OUT/'switchyard.mp4','-vf','scale=960:420:flags=lanczos',*h264(19,'Switchyard | Screening copy'),
           '-c:a','aac','-b:a','160k',OUT/'screen.mp4')
    if 'slow' in tasks:playback();details()
    if 'witness' in tasks or len(sys.argv)==2:witness()

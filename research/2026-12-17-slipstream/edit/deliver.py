"""Export the locked picture, two distribution prints and frame-matched review prints."""
from pathlib import Path
import subprocess as sp
import sys
import json

home = Path(__file__).resolve().parents[1]
out = home / 'outputs'
master = out / 'slipstream.mp4'
previous = home.parent / '2026-12-16-keel/outputs/keel-watch.mp4'
ranges = [(4320,5150)]
clock = 'settb=1/24,setpts=N'
cmd = ['ffmpeg','-y','-v','error','-nostdin','-filter_threads','1','-filter_complex_threads','1']
def encode(name, args, crf, limit=0, sound='copy'):
    control = ['-maxrate',str(limit)+'k','-bufsize',str(2*limit)+'k'] if limit else []
    audio = {'copy':['-c:a','copy'], 'mix':['-c:a','aac','-b:a','240k'], 'mute':['-an']}[sound]
    sp.run([*cmd,*args,'-c:v','libx264','-threads','2','-preset','veryfast','-crf',str(crf),
            *control,'-r','24','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709',
            '-color_trc','bt709',*audio,'-map_metadata','-1','-movflags','+faststart',out/(name+'.mp4')],check=True)
    print(name,flush=True)
def src(path):
    return ['-threads','2','-i',path]
def select(spans):
    return "select='" + '+'.join(f'between(n,{a},{b-1})' for a,b in spans)+"',"+clock
def short(name, spans, scale=''):
    # One 48 kHz sample clock, so each 24 Hz picture corresponds to 2000 samples.
    join = ''.join(f'[m{i}]' for i in range(len(spans)))
    split = ''.join(f'[s{i}]' for i in range(len(spans)))
    audio = f'[0:a]asplit={len(spans)}{split};'
    for i,(a,b) in enumerate(spans):
        n=(b-a)*2000
        audio+=f'[s{i}]atrim=start_sample={a*2000}:end_sample={b*2000},asetpts=PTS-STARTPTS,afade=t=in:ns=480,afade=t=out:ss={n-576}:ns=576[m{i}];'
    audio+=join+f'concat=n={len(spans)}:v=0:a=1[a]'
    graph='[0:v]'+select(spans)+scale+'[v];'+audio
    encode(name, [*src(master),'-filter_complex',graph,'-map','[v]','-map','[a]'],17 if scale else 14,sound='mix')
def run(key):
    if key=='feature':
        for k,w,h,q,rate in [('screen',1280,600,18,4600),('watch',1024,480,21,2200)]:
            encode('slipstream-'+k,[*src(master),'-vf',f'{clock},scale={w}:{h}:flags=lanczos'],q,rate)
    elif key=='reel':
        (home/'evidence/reel.json').write_text(json.dumps(dict(fps=24,exclusive_end=True,spans=ranges),indent=2)+'\n')
        short('reel',ranges,',scale=1280:600:flags=lanczos')
    elif key=='action':
        short('action',[(4602,5032)])
    elif key=='slow':
        # Keep every coded picture. Retime timestamps and the H.264 sequence timing only.
        sp.run([*cmd,'-itsscale','5','-i',home/'screen/native.mp4','-i',home/'sound/slow.m4a',
                '-map','0:v:0','-map','1:a:0','-c','copy','-r','24','-bsf:v','h264_metadata=tick_rate=48/1',
                '-movflags','faststart',out/'slow.mp4'],check=True)
        print('slow',flush=True)
    elif key=='compare':
        f=select([(4602,5032)])
        graph=f'[0:v]{f}[old];[1:v]{f}[new];[old][new]vstack=inputs=2[v]'
        encode('compare',[*src(previous),*src(out/'slipstream-watch.mp4'),'-filter_complex',graph,'-map','[v]'],17,sound='mute')
    else:raise ValueError(key)
if __name__=='__main__':
    for key in sys.argv[1:] or ['action','reel','slow','feature','compare']:run(key)

"""Build the edit from inclusive-in, exclusive-out frame numbers. No time warping."""
import csv, os, json, sys, tempfile, subprocess as sp
from pathlib import Path
import cv2 as cv
import numpy as np
cv.setNumThreads(1)
root = Path(__file__).resolve().parents[1]
out = root / 'outputs'
out.mkdir(exist_ok=True)
fps = 24
W,H = 1344,624

def read_cut():
    with (root / 'edit' / 'cut.tsv').open() as inp:
        return list(csv.DictReader(inp, delimiter='\t'))

def film(rows, dst):
    n = 0
    markers=[]
    args=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}',
          '-r',str(fps),'-i','-','-vf','scale=out_color_matrix=bt709,format=yuv420p',
          '-c:v','libx264','-preset','medium','-threads','3','-crf','15','-colorspace','bt709',
          '-color_primaries','bt709','-color_trc','bt709','-movflags','faststart',str(dst)]
    with sp.Popen(args,stdin=sp.PIPE) as proc:
        for shot in rows:
            name=shot['clip']
            a,b,y=map(int,(shot['in'],shot['out'],shot['top']))
            ev, temp, sat=map(float,(shot['ev'],shot['temp'],shot['sat']))
            cap=cv.VideoCapture(str(root / 'takes' / (name+'.mp4')))
            assert cap.isOpened() and abs(cap.get(cv.CAP_PROP_FPS)-fps)<0.001,name
            assert 0<=a<b<=cap.get(cv.CAP_PROP_FRAME_COUNT), name
            levels=np.arange(256)[:,None]/255
            rgb=np.array([1-temp,1,1+temp])[None,:]
            levels=levels**(2**(-ev*0.56))*rgb
            lut=np.clip((levels*.983+.008)*255+.5,0,255).astype('uint8')[None,:,:]
            start=n
            for ix in range(b):
                ok, fr=cap.read()
                assert ok,(name,ix)
                if ix<a: continue
                if fr.shape[1]!=W:
                    fr=cv.resize(fr,(W,round(fr.shape[0]*W/fr.shape[1])),interpolation=cv.INTER_LANCZOS4)
                assert 0<=y<=fr.shape[0]-H, (name,fr.shape,y)
                frame=cv.LUT(fr[y:y+H],lut)
                if name=='bed':
                    # This stationary reverse angle is the only flip. Keep the fallen barrel camera-right.
                    frame=cv.flip(frame,1)
                if name=='signal':
                    # Pull the burgundy trim closer to the driver's black fascia. Keep skin unaffected.
                    blue,g,r=cv.split(frame.astype(np.float32))
                    excess=np.maximum(r-1.48*g-5,0)*np.clip((blue-.85*g)/16,0,1)
                    frame=cv.merge([blue,g,np.maximum(0,r-.80*excess)]).astype(np.uint8)
                if name=='pass':
                    # Keep the hot red end-plate near the burnt orange of the adjoining takes.
                    bgr=frame.astype(np.float32)
                    blue,g,r=cv.split(bgr)
                    chroma=np.maximum(0,r-np.maximum(g,blue))
                    mix=np.clip((chroma-24)/55,0,1)
                    g+=mix*np.maximum(0,r*.337-g)*.95
                    blue+=mix*np.maximum(0,r*.147-blue)*.84
                    r-=mix*np.maximum(0,r-127)*.52
                    frame=cv.merge([blue,g,r]).astype(np.uint8)
                if sat!=1:
                    g=cv.cvtColor(cv.cvtColor(frame,cv.COLOR_BGR2GRAY),cv.COLOR_GRAY2BGR)
                    frame=cv.addWeighted(frame,sat,g,1-sat,0)
                proc.stdin.write(frame.tobytes())
                n+=1
            cap.release()
            markers.append(dict(clip=name, first=start, until=n, src_in=a, src_out=b, note=shot['description']))
        proc.stdin.close()
        assert proc.wait()==0
    (root / 'evidence' / 'cut.json').write_text(json.dumps(markers,ensure_ascii=False,indent=2)+'\n')
    print(n,'frames',n/fps,'seconds',flush=True)
    return n

def mux(mute, frames):
    track=root/'sound'/'outputs'/'print.flac'
    dur=float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(track)]))
    assert abs(dur-frames/fps)<.002,(dur,frames)
    for fn,params in [('before-the-line',['-c:v','copy']),('screen',['-vf','scale=1008:468:flags=lanczos','-c:v','libx264','-preset','medium','-crf','20','-threads','3'])]:
        sp.run(['ffmpeg','-y','-v','error','-i',str(mute),'-i',str(track),'-map','0:v','-map','1:a',*params,
            '-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart','-metadata','title=越线之前 · Before the Line',
            str(out/(fn+'.mp4'))],check=True)

if __name__=='__main__':
    shots=read_cut()
    if len(sys.argv)>1:
        film(shots,Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            mute=Path(tmp)/'mute.mp4'
            mux(mute,film(shots,mute))

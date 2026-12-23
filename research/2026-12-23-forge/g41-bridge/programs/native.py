"""Render every physical instant of the final street setup. No derived motion."""
import subprocess as sp,hashlib,json
from pathlib import Path
from street import register,build,lens,render,Q
def main():
    lens.LENS_SERIES=7
    register()
    scene=build()
    out=Q/'outputs'
    writer=render.encoder(out/'street-120.mp4',120)
    rows=[]
    for t in range(480):
        im,seg=scene.frame(t)
        writer.stdin.write(im.tobytes())
        rows.append(dict(tick=t,photo=549+t//5,sha256=hashlib.sha256(im.tobytes()).hexdigest(),car=int((seg[:,:,0]==1).sum()),vault=int((seg[:,:,0]==2).sum())))
        if t%50==0:print(t,flush=True)
    writer.stdin.close();assert writer.wait()==0
    base=json.loads((Q/'evidence/plates.json').read_text())
    for r,l in zip(rows[::5],base):
        assert (r['car'],r['vault'])==(l['car'],l['vault'])
    (Q/'evidence/native.json').write_text(json.dumps(rows,indent=1)+'\n')
    sp.run(['ffmpeg','-nostdin','-v','error','-y','-threads','2','-i',str(out/'street-120.mp4'),'-vf','setpts=N/(30*TB)','-r','30','-threads','2','-c:v','libx264','-crf','14','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'street-slow.mp4')],check=True)
if __name__=='__main__':main()

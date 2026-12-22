"""Reproject Silverprint geometry and export native aligned control passes.

Run in the same local asset environment as Silverprint. No model weights needed.
"""
import os, sys, json, hashlib, time, subprocess as sp
from pathlib import Path
import cv2 as cv
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRATCH = ROOT / '.runtime/cosmos-passes'
BASE = HERE.parents[1] / '2026-12-21-silverprint'
GROUND = BASE / 'ground'
W,H=1344,624
cv.setNumThreads(1)
sys.dont_write_bytecode=True
SCRATCH.mkdir(parents=True,exist_ok=True)
# The first four labels follow Silverprint's object order.
NAMES=['sky','left pickup','right pickup','vault','patrol car','road','facade',
       'bridge and street furniture','dividing curb','cable','debris','drum','other traffic']
RGB=np.array([[70,130,180],[255,190,30],[0,92,225],[160,60,170],[0,0,142],
              [128,64,128],[70,70,70],[102,102,156],[220,220,0],[255,255,255],
              [0,210,180],[255,100,0],[0,0,70]],np.uint8)
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()

def setup():
    # Reuse the exact setup function without invoking render-scene.py's top-level export.
    f=GROUND/'render-scene.py'
    src=f.read_text().split("if '--ids' in sys.argv:")[0]
    src=src.replace("relight.coupling.ROOT/'.runtime/silverprint/ground'","SCRATCH")
    src=src.replace("HERE/'markers.json'","SCRATCH/'markers.json'")
    ns={'__file__':str(f),'SCRATCH':SCRATCH}
    exec(compile(src,str(f),'exec'),ns)
    stage=ns['setup']()/'stage'
    for file,body in {
        'print.frag':"""
 if(exportLabels){
   int id=7;
   if(type<4)id=extra>0?12:(type==0?1:(type==1?2:(type==3?3:4)));
   else if(mat==35)id=9;
   else if(mat==39)id=10;
   else if(mat>=40 && mat<=44)id=6;
   else if(mat==26 && w.x>5.55 && w.x<6.4 && w.y>5.9 && w.y<13.6 && w.z<.31)id=8;
   else if(mat==25 && abs(centre.x-12.06)<.002)id=11;
   col=vec4(float(id)/255.,0.,0.,1.);
 }
""",
        'surface.frag':"""
 if(exportLabels)col=vec4(5./255.,0.,0.,1.);
"""
    }.items():
        shader=stage/file
        assert not shader.is_symlink()
        code=shader.read_text()
        if file=="print.frag": code=code.replace("uniform vec3 eye;","uniform vec3 eye,centre;")
        assert code.count(' col=vec4(c,1.);')==1
        code=code.replace('#version 330','#version 330\nuniform bool exportLabels;',1)
        shader.write_text(code.replace(' col=vec4(c,1.);',' col=vec4(c,1.);'+body))
    from production import draw,init
    from route import HIT
    # Single centre sample per pixel, no AA mixing between semantic regions.
    world,scene=init(samples=0)
    scene.prog['exportLabels']=True
    scene.floor['exportLabels']=True
    scene.mist.draw=lambda *args:None
    scene.has_bank=False
    def frame(n):
        x=draw(world,scene,HIT+n)
        d=scene.render.read(components=1,attachment=-1,dtype='f4',alignment=1)
        zb=np.frombuffer(d,np.float32).reshape(H,W)[::-1].copy()
        label=x[:,:,2].copy()
        label[zb==1]=0
        assert label.max()<len(NAMES), np.unique(label)
        # project.camera uses clip_z = -1.0008 * view_z - .20008 and w = -view_z.
        z=.10004/(1.0004-zb)
        return z,label
    return frame,scene.ctx.info['GL_RENDERER']

def stream(name):
    args=['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt',
          'rgb24' if name=='seg' else 'gray','-s',f'{W}x{H}','-r','30','-i','-',
          '-an','-c:v','libx264','-threads','1','-preset','veryfast','-crf','8',
          '-pix_fmt','yuv444p' if name=='seg' else 'yuv420p','-movflags','+faststart',
          '-metadata','comment=Original simulation. See controls/README.md for source credits.',
          str(HERE/(name+'.mp4'))]
    return sp.Popen(args,stdin=sp.PIPE)

def main():
    start=time.monotonic()
    src=GROUND/'ground-120.mp4'
    assert digest(src)==json.loads((GROUND/'render.json').read_text())['sha256'][src.name]
    camera=cv.VideoCapture(str(src))
    assert camera.isOpened() and camera.get(cv.CAP_PROP_FPS)==120
    frame,device=setup()
    names=['depth','seg','edge']
    workers=[stream(name) for name in names]
    stats=[]
    # Auxiliary exact IDs are streamed via a file-backed array.
    labels=np.lib.format.open_memmap(SCRATCH/'ids.npy','w+',np.uint8,(120,H,W))
    try:
        for n in range(480):
            assert camera.grab()
            if n%4: continue
            ok,srcframe=camera.retrieve()
            assert ok and srcframe.shape==(H,W,3)
            edges=cv.Canny(cv.cvtColor(srcframe,cv.COLOR_BGR2GRAY),75,155,L2gradient=True)
            z,label=frame(n)
            labels[n//4]=label
            # Fixed clip-wide inverse depth. Do not let moving cars change the exposure.
            dep=np.rint(255*np.clip((1/z-1/130)/(1/4-1/130),0,1)**.64).astype('uint8')
            for worker,plane in zip(workers,(dep,RGB[label],edges)):
                worker.stdin.write(plane.tobytes())
            stats.append([n,float(z.min()),np.count_nonzero(edges),*np.bincount(
                label.flatten(),minlength=len(NAMES)).tolist()])
            if n in [0,72,124,212,300,476]:
                row=np.hstack([cv.resize(a,(448,208),interpolation=cv.INTER_AREA) for a in (
                    srcframe,cv.cvtColor(dep,cv.COLOR_GRAY2BGR),RGB[label][:,:,::-1],
                    cv.cvtColor(edges,cv.COLOR_GRAY2BGR))])
                cv.imwrite(str(SCRATCH/f'row{n}.png'),row)
            if n%80==0:print(n,round(time.monotonic()-start,2),flush=True)
        assert not camera.grab()
    finally:
        camera.release()
        for w in workers:w.stdin.close()
        codes=[w.wait() for w in workers]
        assert codes==[0]*len(names),codes
    labels.flush()
    np.savez_compressed(HERE/'ids.npz',ids=labels)
    old=np.load(GROUND/'ids.npz')['ids']
    iou={}
    for idx in [1,2,3,4]:
        total=shared=0
        for n in range(0,480,20):
            u,v=labels[n//4]==idx,old[n//5]==idx
            shared+=np.count_nonzero(u&v);total+=np.count_nonzero(u|v)
        iou[NAMES[idx]]=round(shared/total,6)
    del old,labels
    (SCRATCH/'ids.npy').unlink()
    cv.imwrite(str(HERE/'review.jpg'),np.vstack([cv.imread(str(SCRATCH/f'row{n}.png'))
        for n in [0,72,124,212,300,476]]),[cv.IMWRITE_JPEG_QUALITY,95])
    files={}
    for name in names:
        path=HERE/(name+'.mp4')
        cap=cv.VideoCapture(str(path))
        assert cap.get(cv.CAP_PROP_FPS)==30
        hashes=set()
        while True:
            ok,pic=cap.read()
            if not ok: break
            assert pic.shape==(H,W,3)
            hashes.add(hashlib.sha256(pic.tobytes()).hexdigest())
        cap.release()
        assert len(hashes)==120,(name,len(hashes))
        files[path.name]={'sha256':digest(path),'unique_decoded_frames':len(hashes)}
    (HERE/'measurements.tsv').write_text('\t'.join(['physics_frame','nearest_z_m','edge_pixels']+NAMES)+'\n'+
        ''.join('\t'.join(map(str,row))+'\n' for row in stats))
    evidence=dict(source=src.name,source_sha256=digest(src),elapsed_seconds=round(time.monotonic()-start,2),
        derived_files=files,ids_sha256=digest(HERE/'ids.npz'),shape=[120,H,W],fps=30,
        classes=list(zip(NAMES,RGB.tolist())),renderer=device,aligned_24_instant_pooled_iou=iou)
    (HERE/'passes.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(iou,flush=True)

if __name__=='__main__':
    main()

"""One low-memory CPU worker reprojects field captures behind the virtual street."""
from pathlib import Path
import sys,subprocess as sp,json
import numpy as np,cv2
from importlib import import_module
hero=import_module(__import__('os').environ.get('CRANE','finale')).hero
H=Path(__file__).resolve().parents[1];S=H.parent/'2026-12-17-switchyard'
sys.path.insert(0,str(S))
from gaussian.packets import camera_matrix
from gaussian.district import load_placed_numpy
cv2.setNumThreads(1)
def run(pack,dst,exe,hz,start,end):
    dst.mkdir(parents=True,exist_ok=True)
    data=dst.parent/'field.bin'
    if not data.exists():
        cloud=load_placed_numpy()
        g=np.column_stack([cloud['p'],cloud['scale'],cloud['q'],(cloud['rgb']-.5)/.28209479,cloud['a']]).astype('f')
        assert g.shape[1]==14
        g.tofile(data);print('points',len(g),flush=True);del cloud,g
    s=np.load(pack/'state.npz')['state']
    ev=json.loads((pack/'events.json').read_text())
    proc=sp.Popen([str(exe),str(data)],stdin=sp.PIPE,stdout=sp.PIPE)
    coverage=[]
    try:
        for i in range(start,end):
            eye,aim,mm,roll=hero(s,i/hz,ev)
            m=camera_matrix(eye,aim,roll)@np.diag([1.,-1.,-1.,1.])
            proc.stdin.write((' '.join(map(str,[mm*1280/36,*m[:3].ravel()]))+'\n').encode());proc.stdin.flush()
            image=np.frombuffer(proc.stdout.read(1280*720*4),dtype=np.uint8).reshape(720,1280,4)[80:640]
            coverage.append(round(float(image[:,:,3].mean()/255),6))
            assert cv2.imwrite(str(dst/f'{i:04d}.png'),cv2.cvtColor(image,cv2.COLOR_RGBA2BGRA),[cv2.IMWRITE_PNG_COMPRESSION,2])
        proc.stdin.close();assert proc.wait()==0
    finally:
        if proc.poll() is None:proc.terminate();proc.wait()
    (dst/'alpha.json').write_text(json.dumps(dict(before_occlusion_mean_alpha=coverage,start=start,end=end,hz=hz)))
if __name__=='__main__':run(*map(Path,sys.argv[1:4]),*map(int,sys.argv[4:7]))

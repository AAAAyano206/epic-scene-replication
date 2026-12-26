"""Fuse six actual GS renderings into local illumination probes."""
import time,sys,json,cv2 as cv,numpy as np
from pathlib import Path
from probe import probe
def main(scene,model,root):
    start=time.time();root.mkdir(exist_ok=True,parents=True)
    g=np.load(scene/'ground.npz');m=np.load(model)
    data={k:m[k]for k in ['xyz','opacity','color']}
    ids=[2,8,14,20,26,32];frames={i:dict(np.load(root.parent/f'{i:02}.npz')) for i in ids}
    rows=[]
    for i,a in zip(ids,[0,45,90,135,180,-90]):
        j=np.argsort(abs(g['ground_frame']-i))[:4]
        n=np.median(g['ground_normal'][j],0);n=n/np.linalg.norm(n);h=float(np.median(g['ground_height'][j]))
        c=n*(h-.73)
        ray=np.array([0,0,1.])-n*n[2];c+=ray/np.linalg.norm(ray)*(6.95 if abs(a)==90 else 8.38)
        env,seen=probe(data,frames,i,c)
        np.savez_compressed(root/f'{i:02}.npz',env=env,observed=seen,center=c)
        rows.append(dict(frame=i,coverage=float(seen.mean()),center=c.tolist(),elapsed=time.time()-start))
        print(i,seen.mean(),flush=True)
    (root/'probe.json').write_text(json.dumps(rows,indent=1)+'\n')
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

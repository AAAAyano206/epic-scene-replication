from pathlib import Path
import hashlib,numpy as np,json
root=Path(__file__).resolve().parent
def summarize(p):
    out={}
    with np.load(p) as f:
        for key in f.files:
            a=f[key]
            out[key]=dict(shape=list(a.shape),dtype=str(a.dtype),sha=hashlib.sha256(a.tobytes()).hexdigest())
    return out
if __name__=='__main__':
    print(json.dumps(summarize(root/'glass-120hz.npz'),sort_keys=True,indent=2))

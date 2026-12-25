"""Matched directional change against physically rendered camera pairs. No human scores."""
from pathlib import Path
import cv2,numpy as np,json
root=Path(__file__).resolve().parents[1];K=root/'frames'
def load(k,i):return cv2.imread(str(K/k/f'{i:02}.png'))
def scalar(im):
    return cv2.GaussianBlur(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype('float32'),(0,0),3)
def compare(a,b):
    a=a.astype('float64');b=b.astype('float64')
    return dict(mean_abs_error=round(np.abs(a-b).mean(),3),pearson=round(float(np.corrcoef(a,b)[0,1]),4),mae_signal=round(np.abs(a).mean(),3),response=round(np.abs(b).mean(),3))
import sys
fifth='--optics' in sys.argv
fourth='--final' in sys.argv or fifth
third='--film' in sys.argv or fourth
suffix='-optics' if fifth else '-final' if fourth else '-film' if third else ''
out={};rows=[]
for j in [2,4]:
    def material(k):return cv2.imread(str(K/k/f'material{j}.png'),0)
    base='lens';rot='rotate'; pairs=[(base,rot),('trace','turn-trace'),('cast','turn-cast')]
    if third:
        base='film';rot='sweep';pairs=[(base,rot),('cast2','turn-cast2'),('guard','turn-guard')]
    if fourth:pairs[-1]=('fidelity','turn-fidelity')
    if fifth:pairs[1:]=[('fidelity','turn-fidelity'),('optics','turn-optics')]
    assert (material(base)==material(rot)).all()
    mask=cv2.erode((material(base)==2).astype('uint8'),np.ones((13,13),'uint8')).astype(bool)
    focus=[]
    for k,t in pairs:
        a,b=load(k,j),load(t,j);change=(scalar(b)-scalar(a))[mask]
        for r in [a,b]:
            view=cv2.resize(r[390:1074,124:1924],(540,205),interpolation=cv2.INTER_AREA)
            cv2.putText(view,k if r is a else t,(6,25),0,.65,(10,198,255),2,cv2.LINE_AA)
            focus.append(view)
        if k==base:ref=change
        else:out[f'{j}-{k}']=dict(pixels=int(mask.sum()),**compare(ref,change))
    rows.extend([np.hstack(focus[x:x+2]) for x in range(0,len(focus),2)])
cv2.imwrite(str(root/f'proof/response{suffix}.jpg'),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,95])
(root/f'response{suffix}.json').write_text(json.dumps(out,indent=1)+'\n')
print(out)

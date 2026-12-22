"""Inspect weak camera registration using the same landmarks used for the alignment.
These are fit residuals, not withheld landmark ground truth.
"""
from fields import D,build
import numpy as np,json
def main():
    _,uv,marks=build()
    xy=np.stack((uv[:,4:8].mean(1),uv[:,0],uv[:,1]),axis=1)
    delta=xy-marks[:,[0,2,3]]
    distance=np.linalg.norm(delta,axis=2)
    names=['plate','rear_hub','front_hub']
    err={}
    for key,sl in [('roll',slice(30,40)),('landing',slice(40,56)),('slide',slice(60,96))]:
        err[key]={name:dict(median=float(np.median(distance[sl,i])),max=float(distance[sl,i].max())) for i,name in enumerate(names)}
    data={'dimensions':[1344,624],'input':'held','in_sample_residual_px':err,'per_frame_distance_px':np.round(distance,3).tolist()}
    (D/'geometry/registration.json').write_text(json.dumps(data,indent=2)+'\n')
    for k,val in err.items():print(k,' '.join(f'{name} {e["median"]:.2f}' for name,e in val.items()))
if __name__=='__main__':main()

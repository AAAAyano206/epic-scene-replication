"""Recheck comparable metal regions inside the old and resized wheel lips."""
import numpy as np,json
from wheels import projected,image,score,root
res={}
for key in ['r25','r26','seed26']:
    k='pr24' if key=='r25' else 'pr26'
    rows=[];vals=[]
    for i in [2,3,4,6]:
        for j in [0,1]:
            warp,_=projected(k,i,j)
            a=warp(image(k,i));b=warp(image(key,i))
            x=(np.arange(272)-135.5)/380
            radius=np.hypot(x[:,None],x[None,:])
            r=[.282,.297][j];scale=1 if k=='pr24' else [.9458,.9154][j]
            s=score(a,b,(radius>.08*scale)&(radius<(r-.01)*scale))
            rows.append(dict(view=i,rear=bool(j),corr=s));vals.append(s)
    res[key]=dict(rows=rows,median=round(float(np.median(vals)),4),minimum=min(vals))
    print(key,res[key]['median'],res[key]['minimum'])
(root/'log/edge-check.json').write_text(json.dumps(res,indent=1)+'\n')

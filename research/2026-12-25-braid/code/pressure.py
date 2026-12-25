"""Physical input crops in image space, plus an independent check of the actual contact span."""
from pathlib import Path
import cv2,numpy as np,json,sys
D=Path(__file__).resolve().parents[1]
out={}
for run in ['original','refined']:
    grid=[]
    for k,n in [(180,'brlow3'),(240,'brfix3'),(300,'brfirm3')]:
        if run=='refined':n='brpatch'+str(k)
        base=D/'log'/f'{n}-load.json'
        if not base.exists():break
        m=json.loads(base.read_text())['wheels']
        data=json.loads((D/'log'/f'{n}-pressure.json').read_text())
        im=cv2.imread(str(D/('frames/brfix/03.png' if n=='brfix3' else 'checks/'+n+'-03.png')))
        row=[]; out[n]={}
        for ax,x in [('front',398),('rear',1370)]:
            k1=ax+'_left'
            L=1000*data[ax]['contact_length_m'];E=1000*m[k1]['contact_patch_extent_x_m']
            out[n][ax]=dict(crown_mm=round(L,3),mesh_mm=round(E,3),delta_mm=round(E-L,3))
            a=im[732:1000,x:x+384].copy()
            for col,w in [((0,0,0),3),((240,240,240),1)]:
                cv2.putText(a,f'{ax} / {k} kPa / {E:.1f} mm',(8,22),0,.51,col,w,cv2.LINE_AA)
            row.append(a)
        grid.append(np.hstack(row))
    if len(grid)==3:cv2.imwrite(str(D/'proof'/('pressure-'+run+'.jpg')),np.vstack(grid),[1,96])
(D/'contact.json').write_text(json.dumps(out,indent=1)+'\n')
print(out)

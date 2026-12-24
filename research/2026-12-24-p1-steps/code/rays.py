"""Visible interior depth under a closed glass primary surface. No image compositing."""
from pathlib import Path
from PIL import Image
import numpy as np,sys,OpenEXR
from scipy.ndimage import gaussian_filter
p=Path(__file__).resolve().parent.parent
root=Path(sys.argv[1])
out=p/'conds/rays-depth'
out.mkdir(exist_ok=True)
for j in map(int,sys.argv[2] if len(sys.argv)>2 else "123456"):
    def extract(k):
        with OpenEXR.File(str(root/'out/rays'/f'{k}-{j:04}.exr'),separate_channels=True) as f:
            return f.channels()['R'].pixels.copy()
    base=np.array(Image.open(p/'conds/yard-depth'/f'depth_0{j}.png'))/255
    if j==5:
        z=base
    else:
        win=np.array(Image.open(p/'maps'/f'id{j}.png').resize((2048,1152),Image.Resampling.NEAREST))[:,:,1]==219
        x0,x1,bottom={1:(337,688,342),2:(259,698,350),3:(390,634,341),4:(305,502,351),6:(389,635,341)}[j]
        y,x=np.ogrid[:1152,:2048]
        win=win&(x>=2*x0)&(x<=2*x1)&(y<bottom*2)
        ob=extract('IndexOB')
        inside=ob>=101
        depth=np.clip(extract('Depth'),4,600)
        deep=np.clip((1/depth-1/37)/(1/4.85-1/37),0,1)
        # Partial transmission retains glass reflections. Empty rays see through
        # the cabin to the far window; a separate distant rear closure caps range.
        behind=np.where(inside,np.minimum(deep,base),np.maximum(base-.32,0))
        visibility=gaussian_filter(win.astype(float),1.25)
        z=base+.78*visibility*(behind-base)
        print(j,[int((win&(ob==k)).sum()) for k in range(101,105)])
    Image.fromarray(np.rint(z*255).astype('uint8')).save(out/f'depth_0{j}.png')

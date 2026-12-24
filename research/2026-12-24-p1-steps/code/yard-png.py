from pathlib import Path
import OpenEXR,numpy as np, sys
from PIL import Image
src,dest=map(Path,sys.argv[1:])
dest.mkdir(exist_ok=True,parents=True)
for i in range(1,7):
    with OpenEXR.File(str(src/f'Depth-{i:04}.exr'),separate_channels=True) as f:
        z=f.channels()['R'].pixels
        inv=1/np.clip(np.where(z>0,z,600),4,600)
        # Same physical depth normalization for every direction.
        g=np.clip((inv-1/37)/(1/4.85-1/37),0,1)
        Image.fromarray(np.rint(g*255).astype('uint8')).save(dest/f'depth_{i:02}.png')

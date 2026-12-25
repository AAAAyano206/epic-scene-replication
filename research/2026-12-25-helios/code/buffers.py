"""Export condition maps from true primary rays. Replaces no image pixels."""
import sys,json,shutil
from pathlib import Path
import numpy as np,OpenEXR
from PIL import Image
target=Path('inputs')/sys.argv[1];target.mkdir(exist_ok=True,parents=True)
for root in sys.argv[2:]:
    for f in sorted((Path('out')/root).glob('??.json')):
        j=int(f.stem)
        def read(k):
            with OpenEXR.File(str(f.parent/f'{k}-{j:04}.exr'),separate_channels=True) as t:
                return t.channels()['R'].pixels.copy()
        ob,ma,z=read('IndexOB'),read('IndexMA'),read('Depth')
        dep=np.clip((1/np.clip(z,4.,140.)-1/39)/(1/4.85-1/39),0,1)
        for name,arr in [('depth',np.rint(dep*255)),('material',ma),('object',ob)]:
            Image.fromarray(arr.clip(0,255).astype('uint8')).save(target/f'{name}{j}.png')
        for ext in ['png','json']:shutil.copyfile(f.with_suffix('.'+ext),target/f'{j:02}.{ext}')
        print(root,j,'triangle count',json.loads(f.read_text())['triangles'],'glass inside',int((ma==10).sum()),'steering rim',int((ma==21).sum()),'brake',int((ma==6).sum()))

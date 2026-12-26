"""Use measured off-camera light as a prior only, maintain the forward GS directions."""
import numpy as np,cv2 as cv,sys,json
from pathlib import Path
def blend(root,photo):
    q=cv.imread(str(photo),-1)[:,:,::-1]
    h,w=q.shape[:2]
    # Level the horizon on the horizontal circle. No solar disc synthesized.
    rows=json.loads((root/'cams.json').read_text())
    for j,item in enumerate(rows,1):
        cam=np.array(item['mat']);gs=cv.imread(str(root/f'{j}-full.hdr'),-1)[:,:,::-1]
        ih,iw=gs.shape[:2]
        y,x=np.mgrid[:ih,:iw];a=(.5-(x+.5)/iw)*2*np.pi;b=(.5-(y+.5)/ih)*np.pi
        world=np.stack([np.cos(a)*np.cos(b),np.sin(a)*np.cos(b),np.sin(b)],-1)
        ray=world@cam[:3,:3];e=ray[...,2:3]
        # Prior follows the street, not the rotating local vehicle.
        u=np.arctan2(ray[...,0],-ray[...,2])/(2*np.pi)+.56
        v=.5-np.arcsin(np.clip(world[...,2],-1.,1.))/np.pi
        alt=cv.remap(q,((u%1)*w).astype('f'),(v*h).astype('f'),cv.INTER_LINEAR,borderMode=cv.BORDER_WRAP)
        sky=np.array(item['sky']);road=np.array(item['road'])
        white=np.percentile(alt[:int(.28*ih)].mean(2),67)
        target=sky.mean()*.83
        alt=alt*target/max(white,.01)
        # Preserve the centre field of view and regional chroma. Borrow only
        # off-axis contrast. Avoid extending single-camera sky patches over the roof.
        d=world[...,2:3]
        forward=np.clip((-e-.80)*7.,0.,1.)*np.clip((.38-abs(d))*9,0.,1.)
        gutter=np.clip((-d-.07)*2.,0.,1.)
        prior=alt*(1.-gutter*.65)+road*gutter*.65
        out=prior*(1.-.84*forward)+gs*(.84*forward)
        assert cv.imwrite(str(root/f'{j}-hybrid.hdr'),out[...,::-1].astype('f'))
if __name__=='__main__':
    for p in ['arc','lane']:blend(Path('plates')/p,Path('raw/urban.hdr'))

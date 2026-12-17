"""Draw the trained world in the principal camera. GS and meshes share the same calibrated rays."""
import numpy as np
import os, json
def waterfront(folder):
    """Transform calibrated street models by uniform scale and a rigid rotation."""
    for name,side,bank,yard,mult in [('019',-1.,49.,220.,1.62),('024',1.,57.,245.,1.86)]:
        x0,s,y0,y1,z0,_=json.loads((folder/(name+'-capture.json')).read_text())['calibration']
        with np.load(folder/(name+'.npz')) as f:
            p,q,scale,a,rgb=[f[k].astype('f') for k in ('p','q','scale','a','rgb')]
        ym=.5*(y0+y1)
        u=p[:,0]-x0-s*ym;v=p[:,1]-ym
        r=mult/np.hypot(1.,s)
        p[:,0]=side*(bank+r*(u-s*v));p[:,1]=yard+side*r*(s*u+v)
        p[:,2]=-5.46+mult*(p[:,2]-z0)
        half=.5*(np.arctan(s)+(np.pi if side<0 else 0.))
        q=np.cos(half)*q+np.sin(half)*q[:,[3,2,1,0]]*[-1,-1,1,1]
        yield p,q,scale*mult,a,rgb

class District:
    def __init__(self,ctx,path,size):
        from gsplat import rasterization
        import torch
        self.t=torch
        self.draw=rasterization
        self.w,self.h=size
        self.c=ctx.texture(size,4,dtype='f2')
        self.z=ctx.texture(size,1,dtype='f4')
        with np.load(path) as f:
            self.data=[self.tensor(f[k].astype('f')) for k in ('p','q','scale','a','rgb')]
        if os.environ.get('NO_STREET')!='1':
            for facade in waterfront(path.parent.parent/'street'):
                self.data=[torch.cat((x,self.tensor(y)),0)for x,y in zip(self.data,facade)]
        print('3DGS',len(self.data[0]),'device',torch.cuda.get_device_name(),flush=True)
    def tensor(self,x):return self.t.as_tensor(x,dtype=self.t.float32,device='cuda')
    def photograph(self,v,dx,dy):
        t=self.t;w,h=self.w,self.h
        # The colour buffer uses a bottom-left origin. K has that same convention.
        shift=v[:2,:3] @ v[3,:3]
        row=v[:2]-np.outer(shift,v[3])
        f=np.linalg.norm(row[:,:3],axis=1)
        m=np.eye(4)
        m[:2]=row/f[:,None];m[2]=v[3]
        k=np.array([[f[0]*w*.5,0.,w*.5*(1.+shift[0])+dx],[0.,f[1]*h*.5,h*.5*(1.+shift[1])-dy],[0.,0.,1.]])
        # Change camera y sign for a proper rotation and undo the image flip after rasterisation.
        m[1]*=-1;k[1,2]=h-k[1,2]
        with t.inference_mode():
            result,alpha,_=self.draw(*self.data,self.tensor(m)[None],self.tensor(k)[None],w,h,near_plane=1.,far_plane=820.,packed=True,render_mode='RGB+ED',rasterize_mode='antialiased')
            rgba=t.cat((result[0,:,:,:3],alpha[0]),-1).flip(0).half().contiguous().cpu().numpy()
            z=result[0,:,:,3].flip(0).contiguous().cpu().numpy()
            self.c.write(rgba.data);self.z.write(z.data)

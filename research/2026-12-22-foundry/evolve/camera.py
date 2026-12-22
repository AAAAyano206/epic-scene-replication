"""Regularized object-relative perspective correction for observation sampling only."""
from fields import D,smooth
import cv2 as cv,numpy as np,json
def anchors(a):
    return np.stack((a[...,4:8,:].mean(-2),a[...,0,:],a[...,1,:]),axis=-2)
def adjust(uv,marks,save=None):
    z=np.load(D/'geometry/target.npz')['depth'].astype(float)
    # Approximate virtual camera for the weakly registered image.
    focal=1344*32/36
    xy=(uv-np.array([672.,312.]))*z[...,None]/focal
    cloud=np.concatenate([xy,z[...,None]],axis=2)
    center=cloud.mean(1,keepdims=True)
    def project(v):
        return v[...,:2]*focal/v[...,2:3]+np.array([672.,312.])
    observed=marks[:,[0,2,3]]
    par=[]
    for i in range(96):
        def view(x):
            return project((cloud[i]-center[i])@cv.Rodrigues(x[:3])[0].T+center[i]+x[3:])
        # One rigid transform for every point, regularized in radians and meters.
        J=np.stack([((view(x)-uv[i])/.0001) for x in np.eye(6)*.0001],axis=0)
        A=anchors(J).reshape(6,6).T
        b=(observed[i]-anchors(uv[i])).flatten()
        prior=np.array([.095,.095,.11,.125,.125,.40])
        v=np.linalg.solve(A.T@A+np.diag((10/prior)**2),A.T@b)
        par.append(np.clip(v,-1.7*prior,1.7*prior))
    # Use only even-time fit estimates. Interleaved odd times check fit to the same guide.
    fit=np.array(par)[::2];fit=smooth(fit,2)
    params=np.stack([np.interp(np.arange(96),np.arange(0,96,2),v) for v in fit.T],1)
    out=np.stack([project((cloud[i]-center[i])@cv.Rodrigues(x[:3])[0].T+center[i]+x[3:]) for i,x in enumerate(params)])
    sl=np.arange(31,94,2)
    err=lambda a:np.linalg.norm(anchors(a)[sl]-observed[sl],axis=2)
    e0,e1=err(uv),err(out)
    take=bool(e1.mean()<.90*e0.mean() and np.max(np.abs(out-uv))<110 and np.max(e1.mean(0)-e0.mean(0))<3)
    if save:
        save.write_text(json.dumps(dict(accepted=take,frames=sl.tolist(),before_px=e0.mean(0).tolist(),after_px=e1.mean(0).tolist(),
            baseline=float(e0.mean()),candidate=float(e1.mean()),max_delta=float(abs(out-uv).max()),
            translation_m_and_rotation_rad_order='rx ry rz tx ty tz',parameters=params.tolist()),indent=2)+'\n')
    return out if take else uv
if __name__=='__main__':
    from fields import build
    _,uv,marks=build()
    adjust(uv,marks,D/'geometry/camera-check.json')
    print(str(json.loads((D/'geometry/camera-check.json').read_text()))[:488])

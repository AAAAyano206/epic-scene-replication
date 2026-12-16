"""Crane, chase and runout move on one continuous clock. No cuts or speed ramps."""
import math
import numpy as np

def unit(x):return x/np.linalg.norm(x)
def perspective(eye,aim,fov,aspect):
    f=unit(aim-eye)
    side=unit(np.cross(f,[0,0,1]))
    up=np.cross(side,f)
    v=np.eye(4)
    v[:3,:3]=np.array([side,up,-f])
    v[:3,3]=-v[:3,:3] @ eye
    z0=.068;z1=4400.
    d=1/math.tan(math.radians(fov*.5))
    p=np.array([[d/aspect,0,0,0],[0,d,0,0],[0,0,(z1+z0)/(z0-z1),2*z1*z0/(z0-z1)],[0,0,-1.,0]])
    return p @ v

def curve(knots,t):
    a=np.array(knots,float)
    # Nonuniform Hermite curves. Zero endpoint velocities, monotone tangents inside.
    delta=np.diff(a[:,1:],axis=0)/np.diff(a[:,0])[:,None]
    x,y=delta[:-1],delta[1:]
    tangent=np.zeros_like(a[:,1:])
    tangent[1:-1]=np.where(x*y>0.,2*x*y/np.where(x+y==0.,1.,x+y),0.)
    k=np.clip(np.searchsorted(a[:,0],t,'right')-1,0,len(a)-2)
    w=a[k+1,0]-a[k,0];s=np.clip((t-a[k,0])/w,0.,1.)
    return (1.+2*s)*(1-s)**2*a[k,1:]+s*s*(3.-2*s)*a[k+1,1:]+w*s*(1-s)*((1-s)*tangent[k]-s*tangent[k+1])

def track(data,witness=False):
    pos=data['pos']
    centre=pos[:,0]+data['rot'][:,0,:,2]*.926
    # Smooth only the rig target. Never smooth or reposition vehicles.
    def smooth(x,sigma):
        k=int(3*sigma);q=np.exp(-.5*np.square(np.arange(-k,k+1)/sigma))
        return np.stack([np.convolve(np.pad(col,k,mode='reflect',reflect_type='odd'),q/q.sum(),'valid') for col in x.T],axis=1)
    mid=smooth(centre,25)
    h=smooth(centre,14)
    mid[:,2]=h[:,2]
    keys=[
        # clock, eye xyz offset, look xyz offset, vertical field, yellow weight
        (0,2.14,-11.61,2.73,0,-.5,-.3,30,.41),
        (.93,1.08,-8.93,4.24,.13,-.45,-.25,32,.43),
        (1.57,1.22,-8.75,4.34,.21,-.27,-.21,32,.47),
        (2.8,.6,-10.4,5.9,.24,.0,-.16,35,.49),
        (4.18,.15,-15.,11.9,0,1.97,-.25,36,.5),
        (5.57,-2.9,-16.,13.39,.06,2.89,-.0,36,.48),
        (6.72,-4.35,-17.91,11.53,.19,4.91,.36,39,.39),
        (7.6,-5.28,-15.08,8.5,.37,4.67,.37,40,.33),
        (8.2,-6.13,-10.78,5.8,.52,2.77,.11,38,.19),
        (8.83,-4.88,-4.43,2.63,.62,1.31,-.22,38,.021),
        (9.27,-4.99,-1.95,1.85,.28,.62,-.18,38,0.),
        (9.86,-6.52,1.64,2.14,.08,.15,.12,41,0.),
        (10.83,-4.32,5.33,1.51,.0,.0,.02,40,0.),
        (11.95,-1.89,6.83,1.27,.0,.07,.03,36,0.),
        (13.37,.42,7.14,.51,.1,.26,.0,31,0.),
        (15.19,2.12,7.57,.08,.02,.27,.0,29,0.),
        (17.32,4.26,5.07,-.085,-.03,.08,.04,30,0.),
        (17.91,4.26,5.07,-.085,-.03,.08,.04,30,0.)]
    out=[]
    for i in range(len(pos)):
        t=i/120
        k=curve(keys,t)
        a=mid[i];b=pos[i,1]+[0.,0.,.63]
        origin=a*(1-k[7])+b*k[7]
        eye=origin+k[:3];aim=origin+k[3:6]
        # Reaction to actual impulses, returning to zero rather than accumulated drift.
        for n in np.nonzero(np.linalg.norm(data['contact_impulse'][max(0,i-40):i+1,0],axis=1)>75)[0]:
            u=max(0,i-40)+n
            scale=min(.067,np.linalg.norm(data['contact_impulse'][u,0])*.000014)
            age=(i-u)/120
            aim[2]+=scale*np.sin(age*59.)*math.exp(-age*17.)
        if witness:
            eye=a+[12.,-14.,10.]
            aim=a+[1.,2.,0.]
            k[6]=39.
        # Continuous vertical lens shift. Protect the full uncrushed envelope even while inverted.
        vp=perspective(eye,aim,k[6],32/15)
        if not witness:
            offset=curve([(0.,.051),(.78,.135),(1.31,.135),(2.33,.018),(4.8,.0),(7.11,.014),
                (7.86,.054),(8.47,.206),(8.91,.224),(9.47,.17),(9.96,.133),(10.74,.179),
                (11.29,.181),(11.9,.184),(12.7,.151),(13.27,.137),(14.2,.017),(17.92,.01)],t)[0]
            vp[1]+=offset*vp[3]
        out.append((eye,aim,k[6],vp))
    return out

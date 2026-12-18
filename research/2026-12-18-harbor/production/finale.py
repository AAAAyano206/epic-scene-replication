"""Uncut crane, based on world-space motion. Keep the side of the crash visible."""
import numpy as np, math
def smooth(a,b,t):
    u=np.clip((t-a)/(b-a),0.,1.)
    return u*u*(3.-2.*u)
def hero(state,t,events,original=None):
    # Fixed-offset cable camera on west side before turning into the open junction.
    i=int(np.clip(round(t*120),0,len(state)-1))
    w=np.hanning(99);q=np.clip(np.arange(i-49,i+50),0,len(state)-1)
    xy=(state[q,:,:2]*w[:,None,None]).sum(0)/w.sum()
    rigs=xy[:3];focus=rigs.mean(axis=0)
    held=smooth(51.6,53.4,t)*(1-smooth(54.4,57.8,t))
    impact=xy[11:13].mean(axis=0)
    target=focus*(1-.53*held)+impact*.53*held
    u=smooth(49.8,53.8,t);z=smooth(53.0,57.1,t);wide=smooth(54.,58.8,t)
    lift=2.1+5.15*smooth(46.3,48.4,t)+4.6*u+8*z
    eyex=target[0]-9.5-3*u-12*wide
    eyey=target[1]-11.2-4.6*u-3*wide
    # The east-west avenue passes under the final crane. Keep it clear of facades.
    eyey+=max(0,627-eyey)*smooth(351,363,eyex)
    eye=np.array((eyex,eyey,lift))
    look=np.array((target[0],target[1],1.01+.5*held))
    roll=-.8+1.7*u-1.2*wide
    lens=23.9-3.3*smooth(49,50.9,t)-2.3*held+4*wide
    for e in events:
        if isinstance(e,dict) and e.get('impulse',0)>7000:
            dt=t-e['t']
            if 0<dt<.40:
                pulse=math.sin(61*dt)*math.exp(-9.3*dt)
                eye[2]+=.044*pulse;roll+=.39*pulse
    return eye,look,lens,roll

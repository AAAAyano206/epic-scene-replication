"""Counter-camera travelling above the north approach, looking into the incoming unit."""
from finale import smooth, close_events
import numpy as np, math
def hero(state,t,events,original=None):
    first,second=close_events(events)
    i=int(np.clip(round(t*120),0,len(state)-1))
    w=np.hanning(107);q=np.clip(np.arange(i-53,i+54),0,len(state)-1)
    xy=(state[q,:,:2]*w[:,None,None]).sum(0)/w.sum()
    base=.275*(xy[0]+xy[1])+.45*xy[2]
    k=smooth(54.7,56.65,t)
    finish=smooth(60.,64.,t)
    hold=smooth(56.0,57.55,t)*(1-smooth(59.95,63.8,t))
    guide=.45*xy[2]+.16*(xy[0]+xy[1])+.13*xy[11]+.1*xy[12]
    aim=(1-hold)*base+hold*guide
    eye=np.array((340+8.2*(1-k)+1.7*k+finish*0.,base[1]+15.4+8.7*k,5.3+5.8*smooth(51,54.3,t)+9.1*k+12*finish))
    # A fixed crane over the intersection during both contacts. The retreat
    # keeps all the metal in view without crossing a vehicle or a facade.
    eye[1]=eye[1]*(1-k)+(669.3-21.5*smooth(60.0,62.15,t))*k
    eye[0]+=3.2*smooth(first-.1,second+.2,t)
    eye[0]+=31.3*smooth(61.47,64.6,t)
    look=np.r_[aim,1.04+.25*k]
    roll=.82-1.37*k+finish*.44
    for ts in (first,second):
        dt=t-ts
        if 0<dt<.42:
            amp=math.exp(-10*dt)*math.sin(dt*56)
            roll+=.53*amp;eye[2]+=.063*amp
    return eye,look,24.35-5.8*k+finish*2.,roll

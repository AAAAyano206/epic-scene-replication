"""One ground-level lens tracks the second car from the junction until it stops."""
import numpy as np
def hero(state,t,events,original=None):
    # Freeze the lens to the measured reference path for all variants.
    import os
    if not hasattr(hero,'reference'):
        hero.reference=np.load(os.environ['ROOTPACK']+'/physics/state.npz')['state']
    state=hero.reference
    dt=t-58.87
    def smooth(x):
        v=np.clip(x,0,1)
        return v*v*(3-2*v)
    drop=smooth((dt-.02)/.86)
    sweep=smooth((dt+.32)/4.6)
    pos=np.array([337.6-17.*sweep,654.2-.86*sweep,1.27+.32*sweep])
    car=state[min(len(state)-1,max(0,round(t*120))),12,:3]
    aim=np.array([car[0],car[1],1.05+.31*np.clip(car[2],0,2.45)])
    aim[0]=min(aim[0],355.)
    a=dt if dt>0 else 0
    impulse=np.exp(-6*a)*np.sin(44*a)
    pos[2]+=.065*impulse
    return pos,aim,32.-12.*drop+14*sweep,-1.4+1.61*impulse+2.8*sweep

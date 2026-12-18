"""One uninterrupted cable crane. Event times and release depend on the replay."""
import numpy as np, math
def smooth(a,b,t):
    u=np.clip((t-a)/(b-a),0.,1.)
    return u*u*(3.-2.*u)
def close_events(events):
    if isinstance(events,dict):events=events['events']
    hits={}
    for e in events:
        if not isinstance(e,dict) or e['t']<54:continue
        pair={e['a'],e['b']}
        if 'vault' in pair and pair&{'police8','police9'}:
            hits.setdefault(next(iter(pair-{'vault'})),e['t'])
    return sorted(hits.values()) if len(hits)==2 else [58.025,58.8]
def hero(state,t,events,original=None):
    first,second=close_events(events)
    i=int(np.clip(round(t*120),0,len(state)-1))
    w=np.hanning(95);q=np.clip(np.arange(i-47,i+48),0,len(state)-1)
    xy=(state[q,:,:2]*w[:,None,None]).sum(0)/w.sum()
    focus=xy[0]*.27+xy[1]*.27+xy[2]*.46
    # Easing starts before contact. Do not center on approaching police while still distant.
    impact=.5*xy[11]+.5*xy[12]
    delta=impact-focus
    delta*=min(1.,12/max(.01,float(np.linalg.norm(delta))))
    held=smooth(first-.84,second,t)*(1-smooth(second+1.25,second+4.75,t))
    target=focus+.49*held*delta
    u=smooth(first-3.55,first+.42,t);z=smooth(second-.45,second+3.5,t)
    wide=smooth(second+.78,64.,t)
    # Hold the intersection in view for both bodies to roll, then release.
    lock=smooth(first-.94,first+.76,t)*(1-smooth(second+1.2,second+4.7,t))
    anchor=xy[2]*.38+(xy[0]+xy[1])*.14+xy[11]*.21+xy[12]*.13
    anchor[0]=min(anchor[0],xy[2,0]+3.)
    target=target*(1-lock)+anchor*lock
    lift=4.55+3.12*smooth(51.2,53.1,t)+4.7*u+10.2*z
    ex=target[0]-8.05-1.4*u-14*wide
    ey=target[1]-14.1-3.3*u-3*wide
    # The camera must stay over one of the two intersecting roads.
    ey+=max(0.,628.6-ey)*smooth(346.,352.,ex)
    ex=ex*(1-lock)+340.6*lock
    ey=ey*(1-lock)+619.4*lock
    eye=np.array((ex,ey,lift))
    look=np.array((target[0],target[1],1.07+.35*held))
    roll=-.9+1.45*u-.8*wide
    lens=24.5-2.3*smooth(first-3,first-1,t)-2.9*held-2.6*wide
    lens=lens*(1-lock)+19.75*lock
    for ts in [first,second]:
        dt=t-ts
        if 0<dt<.38:
            pulse=math.sin(54*dt)*math.exp(-10.4*dt)
            eye[2]+=.049*pulse;roll+=.48*pulse
    return eye,look,lens,roll

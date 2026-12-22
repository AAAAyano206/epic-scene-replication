"""Recheck roll error on the calibrated segment only, including the early draft."""
from guide import E, angles, clock, grid, json, np, old, phase

def draft_clock():
    t=np.arange(96,dtype=float)
    x=np.clip((t-14)/26,0,1)
    t+=6*x**3*(10-15*x+6*x*x)
    v=phase['speed_m_s'][44:]
    length=np.cumsum((v[1:]+v[:-1])/48.)
    # A robust estimate of motion arc length. Only use source travel for the sliding phase.
    va=np.percentile(np.linalg.norm(grid[50:,0],axis=-1),70,axis=(1,2))
    arc=np.maximum(.002,va)**.64
    arc=np.convolve(np.pad(arc,(1,1),mode='edge'),[.2,.6,.2],mode='valid')
    t[45:]=np.interp(length/length[-1],np.r_[0,np.cumsum(arc)]/arc.sum(),np.arange(50,96))
    t[41:56]=np.convolve(t,[.05,.13,.2,.24,.2,.13,.05],mode='same')[41:56]
    t[95]=95.
    assert np.all(np.diff(t)>0) and t[40]==46 and t[0]==0 and t[95]==95
    return t

def report(t):
    err = np.abs(angles(t) - phase['roll_deg'])[14:45]
    return dict(mean_deg=float(err.mean()), peak_deg=float(err.max()),
                peak_frame=int(14+np.argmax(err)), frame40_source=float(t[40]),
                landing_mean_stride=float(np.diff(t[37:45]).mean()),
                max_stride_change_before_last=float(np.max(np.abs(np.diff(t,n=2)[:-1]))),
                last_stride=float(t[-1]-t[-2]))

if __name__=='__main__':
    info = dict(window='14..44 inclusive, empirical Light roll table vs 120 Hz solver',
                light=report(np.arange(96)), held=report(old),
                draft=report(draft_clock()), motion=report(clock()))
    (E/'angle-clock.json').write_text(json.dumps(info,ensure_ascii=False,indent=1,allow_nan=False)+'\n')

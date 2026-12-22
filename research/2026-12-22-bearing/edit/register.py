"""Cross-check independent passes at coincident 30 and 24 Hz instants, and audit ID visibility."""
import json,numpy as np,cv2 as cv
from guide import d,s,o,load
cv.setNumThreads(1)
stats={}
for key in ('ids','parts'):
    src=np.load(s/(key+'.npz'))[key][::5]
    tgt=load(key)[::4]
    assert src.shape==tgt.shape==(24,624,1344)
    stats[key]={'unique':np.unique(tgt).tolist(),'changed_px':int(np.sum(src!=tgt)),'by_class':{}}
    for value in np.unique(tgt):
        x,y=src==value,tgt==value
        stats[key]['by_class'][str(value)]=round(float((x&y).sum()/(x|y).sum()),7)
q=load('identity');p=load('parts')
assert np.array_equal((q>=1)&(q<=4),(p==1)|(p==2))
wheel=np.array([np.sum(q==i,axis=(1,2)) for i in range(1,5)])
stats['wheel_min_pixels']=25
stats['visible_per_wheel']=(wheel>=25).sum(axis=1).tolist()
stats['all_visible_frames']=np.flatnonzero(np.all(wheel>=25,axis=0)).tolist()
stats['plate_frames']=int(np.count_nonzero((q==10).any(axis=(1,2))))
stats['note']='The pixel threshold only indicates visibility of the projected source. Generated content requires separate human or model review.'
(d/'evidence'/('registration-refit.json' if s.name=='refit' else 'registration-seat.json' if s.name=='seat' else 'registration.json')).write_text(json.dumps(stats,indent=2)+'\n')
print(stats['ids']['changed_px'],stats['parts']['changed_px'],stats['visible_per_wheel'],len(stats['all_visible_frames']),stats['plate_frames'])

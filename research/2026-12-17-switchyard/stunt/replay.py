"""Rebuild the released cache in one uninterrupted run from t=0."""
from world import World, Path, json, np
import sys
def simulate(lib,cfg):
    world=World(lib,cfg['params']);world.reset();world.set_pair(cfg['pair'])
    summary=world.advance(64,True)
    return world,summary
def assess(w,z):
    poses=w.pose
    for i in (11,12):
        a=poses[:,i]
        print(i, "roll,pitch,maxheight", np.round([np.abs(np.unwrap(a[:,5])).max(),np.abs(a[:,4]).max(),a[:,2].max()],2),"rest", a[-1,:6].round(2))
    print('pulses',[(e['t'],e['a'],e['b']) for e in w.events() if e['b'] in ('police8','police9')])
    print('metrics',z.round(3).tolist())
if __name__=='__main__':
    lib,out=sys.argv[1:3]
    cfg=json.loads(Path(__file__).with_name('dispatch.json').read_text())
    w,z=simulate(lib,cfg);assess(w,z)
    assert min(z[:2])>50 and .1<abs(z[0]-z[1])<1.5 and min(z[2:4])>6500
    assert min(z[4:6])>2.9 and z[8]+z[9]+z[12]<1e-6 and z[11]>5
    w.export(out,z)

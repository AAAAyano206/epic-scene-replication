from solve import *
from scipy.spatial.transform import Rotation
def pick(line):
    i=int(line.split()[0])
    pars=json.loads(line[line.index('{'):])
    res,xml=run(5,**pars)
    a=np.array([[f[n] for n in NAMES] for f in res['stream']])
    rot=Rotation.from_quat(a[:,0,[4,5,6,3]])
    roll=np.rad2deg(np.sum((rot[:-1].inv()*rot[1:]).as_rotvec(),0))
    peak=np.max(a[:,0,2])
    ends=a[-1,:,0]
    fit=a[:,:,0].min()>-6.6 and a[:,:,0].max()<9.5 and a[:,:,1].max()<80 and -1<min(ends)
    if not fit:return
    high=[e for e in res['events'] if e['impulse']>2000 and 'curb' not in str(e['pair']) and 'road' not in str(e['pair'])]
    if len(set(tuple(e['pair']) for e in high))<3:return
    print(i, round(peak,2),np.rint(roll).astype(int), round(a[-1,0,-1],2), np.round(a[-1,:,1],1),np.round(a[-1,:,0],1),[(round(e['at'],2),''.join(s[0:2] for s in e['pair'])) for e in high],round(max(e['depth'] for e in res['events']),3),flush=True)
if __name__=='__main__':
    from multiprocessing import Pool
    with Pool(3) as p:p.map(pick,open('.runtime/impact/cases.txt').readlines())

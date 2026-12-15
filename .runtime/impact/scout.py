from solve import *
from multiprocessing import Pool
import random
def case(i):
    r=random.Random(34532+i)
    pars=dict(black=r.uniform(3.11,4.4),speed=r.uniform(26,36),angle=r.uniform(-.09,.063),cg=r.uniform(.77,.96),lag=r.uniform(12,24),follow=r.uniform(1,5),tail=r.uniform(19,28),rear=r.uniform(-.06,.06))
    res,xml=run(3.8,**pars)
    ar=np.array([[f[n] for n in NAMES] for f in res['stream']])
    cnt=min(ar[:,0,-1])
    if cnt>-.78: return
    print(i,round(cnt,3),np.round(ar[:,:,0].min(0),2).tolist(),np.round(ar[:,:,0].max(0),2).tolist(),np.round(ar[:,:,2].max(0),2).tolist(),[(round(e['at'],2),e['pair']) for e in res['events'] if e['impulse']>3000],json.dumps(pars),flush=True)
if __name__=='__main__':
    with Pool(4) as p:p.map(case,range(900),chunksize=5)

"""Counterfactual search. No roll actuator. Keep the shoulder impact at ~0.5s.
Only coarse proxies, no results are measurements of a production car."""
import world, numpy as np, json,sys,itertools
from concurrent.futures import ProcessPoolExecutor
scene=world.scene
def sample(item):
    v,right,h,dx=item
    x=.33-.50*(v-3.8)
    xml=scene().replace('pos=".33 .2',f'pos="{x} .2').replace('5.93 13.4 .135',f'{right} 13.4 {h/2}').replace('.15 5 .135',f'.15 5 {h/2}')
    for t in [-1.6,3.9]:
        xml=xml.replace(f'pos="{t} 11 .81"',f'pos="{t+dx} 11 .81"')
    world.scene=lambda:xml
    r=world.run(0,v)
    return dict(inputs=item,**r)
if __name__=='__main__':
    items=list(itertools.product([5.5,7.,8.5,10.,11.5,13.],[5.91,6.13,6.32],[.18,.32,.42],[-.5,0.]))
    with ProcessPoolExecutor(6) as pool:
        for row in pool.map(sample,items):print(json.dumps(row),flush=True)

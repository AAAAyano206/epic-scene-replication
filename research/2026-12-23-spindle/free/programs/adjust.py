"""Redistribute safe mass toward its base and check vault attitude as well as roll."""
import line as world,itertools,sys, numpy as np, json, tempfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
scene=world.scene
def sample(item,root=None):
    v,right,h,dx,mu,low,ballast,reinforce=item
    x=.33-.50*(v-3.8)
    xml=scene().replace('pos=".33 .2',f'pos="{x} .2').replace('5.93 13.4 .135',f'{right} 13.4 {h/2}').replace('.15 5 .135',f'.15 5 {h/2}')
    xml=xml.replace('<freejoint name="box"/>',f'<freejoint name="box"/><inertial pos="0 0 -{low}" mass="{ballast}" diaginertia="{.83*ballast} {1.03*ballast} {.97*ballast}"/>')
    for j,t in enumerate([-1.6,3.9]):
        y=11.
        xml=xml.replace(f'pos="{t} 11 .81"',f'pos="{t+dx} {y} .81"')
    world.scene=lambda:xml
    with tempfile.TemporaryDirectory() as td:
        world.E=Path(td) if root is None else Path(root)/'evidence'
        r=world.run(0,v,mu,save=True,reinforce=reinforce)
        a=np.genfromtxt(world.E/'states.csv',delimiter=',',names=True).view(np.recarray)
        tilt=np.degrees(np.arccos(np.clip(1.-2*(a.bi*a.bi+a.bj*a.bj),-1,1)))
        return dict(inputs=item,shell_max=round(float(a.shell.max()),4),tilt=round(float(tilt.max()),2),vz=round(float(a.bz.max()),2),stretch=round(float(max(a.len0.max()-r["rest_lengths"][0],a.len1.max()-r["rest_lengths"][1])),2),**r)
if __name__=='__main__':
    items=list(itertools.product([6.6,7.,7.4,7.8,8.2,8.6,9.,9.4],[5.9,5.95,6.,6.05],[.285,.32],[-.55],[.44],[.6],[8700],[1.,1.45,2.]))
    with ProcessPoolExecutor(6) as pool:
        for row in pool.map(sample,items):print(json.dumps(row),flush=True)

"""Redistribute safe mass toward its base and check vault attitude as well as roll."""
import taut as world,itertools,sys, numpy as np, json, tempfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
scene=world.scene
def sample(item,root=None):
    v,right,h,dx,mu,low,ballast,reinforce=item
    x=.33-.50*(v-3.8)
    xml=scene().replace('pos=".33 .2',f'pos="{x} .2').replace('5.93 13.4 .135',f'{right} 13.4 {h/2}').replace('.15 5 .135',f'.15 5 {h/2}')
    xml=xml.replace('<freejoint name="box"/>',f'<freejoint name="box"/><inertial pos="0 0 -{low}" mass="{ballast}" diaginertia="{.83*ballast} {1.03*ballast} {.97*ballast}"/>')
    for j,t in enumerate([-1.6,3.9]):
        y=3.23+np.sqrt(8.42**2-(t+dx-x-[-.85,.85][j])**2-.37**2)
        xml=xml.replace(f'pos="{t} 11 .81"',f'pos="{t+dx} {y} .81"')
    world.scene=lambda:xml
    with tempfile.TemporaryDirectory() as td:
        world.E=Path(td) if root is None else Path(root)/'evidence'
        r=world.run(0,v,mu,save=True,reinforce=reinforce)
        a=np.genfromtxt(world.E/'states.csv',delimiter=',',names=True).view(np.recarray)
        tilt=np.degrees(np.arccos(np.clip(1.-2*(a.bi*a.bi+a.bj*a.bj),-1,1)))
        return dict(inputs=item,shell_max=round(float(a.shell.max()),4),tilt=round(float(tilt.max()),2),vz=round(float(a.bz.max()),2),stretch=round(float(max(a.len0.max(),a.len1.max())-8.48),2),**r)
if __name__=='__main__':
    items=list(itertools.product([7.,7.5,8.,8.5,9.,9.5,10.],[5.91,5.96,6.,6.05],[.36],[-.55],[.46],[.60],[8700],[1.,2.,3.,4.]))
    with ProcessPoolExecutor(6) as pool:
        for row in pool.map(sample,items):print(json.dumps(row),flush=True)

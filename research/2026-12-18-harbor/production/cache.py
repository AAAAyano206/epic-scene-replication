"""Build debris in a separate workspace against a complete pickup replay."""
from pathlib import Path
import argparse,shutil,subprocess as sp,sys
p=argparse.ArgumentParser()
p.add_argument('src',type=Path)
p.add_argument('dest',type=Path)
a=p.parse_args()
K=Path(__file__).resolve().parents[2]/'2026-12-17-switchyard'
o=a.dest
assert o.resolve()!=K and not (o/'physics/state.npz').exists()
for d in ['physics','structure','impact']:(o/d).mkdir(exist_ok=True,parents=True)
for q in ['state.npz','events.json']:shutil.copyfile(a.src/'pack/full-remapped'/q,o/'physics'/q)
shutil.copyfile(a.src/'structure-cache.npz',o/'structure/structure-cache.npz')
src=(K/'impact/solve.py').read_text()
rejoin='rejoin' in a.src.name or (a.src/'source/coupled.json').exists()
for old,new in [('x=350.0;y=634.0','x=365.2;y=631.04'),('346.0+i*1.20,631.0','361.5+i*1.20,630.6'),('(51.5,58.5)','(48.,64.)'),('(40.0,48.0)','(38.,57.)'),('1.9 if j<2','2.03 if j<2'),('1.05 if j<2','1.085 if j<2'),('2.56 if j<2','2.85 if j<2')]:
    assert old in src
    src=src.replace(old,new)
if rejoin:
    src=src.replace('365.2;y=631.04','330.0;y=638.1').replace('363.1+i*1.20,632.27','361.5+i*1.20,630.6').replace('361.5+i*1.20,630.6+(i&1)*.76','347.6+(i%4)*.96,649.45+(i%4)*.43+(i//4)*.99')
# Move the long bus shelter into two pavements. Reduce the middle of the
# breakaway fence, which had trapped whole boards against the truck cabs.
src=src.replace('x=332.0+i*2.65;y=473.8', 'x=327.2 if i<4 else 352.8;y=478.+2.4*(i%4)')
src=src.replace('333.0+i*3.15,469.1','347.8+i*.95,467.1')
src=src.replace("dim[2]>.78","dim[2]>.47").replace("cols=2;rows=3","cols=3;rows=4")
src=src.replace('296.15+math.sin(i)*.08','299.65+math.sin(i)*.08').replace('295.35)','301.85)')
src=src.replace('x=340.0+math.sin(i)*.12','x=341.2+math.sin(i)*.22')
src=src.replace('pos="0 0 .584"', 'priority="2" friction=".16 .003 .0008" pos="0 0 .584"').replace('pos="0 0 {h*.73}"','priority="2" friction=".14 .002 .0005" pos="0 0 {h*.73}"')
src=src.replace('geom type="box" pos="0 0 1.4"', 'geom type="box" priority="2" friction=".21 .003 .0009" pos="0 0 1.4"')
# Replace the bluff, vertical pickup box by a bonnet, a raked screen and cabin.
# These only drive breakaway props. Primary bodies still use the dynamics replay.
src=src.replace("def proxy(j):", """def proxy(j):
    if j<2:
        return ('<geom type="box" size="1.02 1.83 .42" pos="0 -.83 .62" mass="1390" friction=".2 .002 .0004" priority="3" contype="2" conaffinity="1"/>'
        '<geom type="box" size=".89 1.16 .44" pos="0 -.33 1.49" mass="590" friction=".14 .002 .0004" priority="3" contype="2" conaffinity="1"/>'
        '<geom type="box" size=".89 .14 .54" pos="0 1.09 1.48" quat=".953717 .300706 0 0" mass="190" friction=".09 .001 .0003" priority="3" contype="2" conaffinity="1"/>'
        '<geom type="ellipsoid" size="1.14 1.47 .54" pos="0 1.405 .727" mass="780" friction=".16 .002 .0004" priority="3" contype="2" conaffinity="1"/>')
""")
src=src.replace("    return groups", """    add=lot('channel_markers',(50.0,57.5))
    for j in range(6):
        y=578.+j*2.07
        add(j,'rail',(340.,y,.365),(.095,.095,.73),1.3,'vermilion')
        add(j,'foot',(340.,y,.042),(.48,.58,.084),4.0,'tyre')
        add(j,'board',(340.,y,.56),(.136,.136,.115),.15,'ivory')
    return groups""")
(o/'impact/solve.py').write_text(src)
sp.run([sys.executable,o/'impact/solve.py',o/'physics/state.npz'],check=True)
(o/'evidence').mkdir(exist_ok=True)
import runpy
sys.path.insert(0,str(K))
traffic=runpy.run_path(str(K/'stage/traffic.py'))
generate=traffic['generate']
generate.__globals__.update(ROOT=o,TABLE=o/'evidence/traffic.json')
generate()
if (a.src/'source/coupled.json').exists():
    import json
    summary=json.loads((a.src/'source/coupled.json').read_text())
    active={r['name']:r['travel_m'] for r in summary['plasticity']['panels'] if r['travel_m']>0}
    assert set(active)=={'police8_crush_wheel_0','police9_crush_wheel_2'}
    wheels=[dict(id=f'police{8+i}',centre=[-.8,-1.46 if not i else 1.46,.34],time=summary['summary'][i],travel=active[f'police{8+i}_crush_wheel_{i*2}']) for i in range(2)]
    (o/'structure/wheel-travel.json').write_text(json.dumps(wheels,indent=2)+'\n')

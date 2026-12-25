"""Extend the verified mould recipe in a staging directory. Keep geometric and optical controls separate."""
from pathlib import Path
import os
root17=Path(__file__).resolve().parent
group17=os.environ['PRISM_GROUP']
changes17={'section':['geometry.py','ride.py','light.py','field.py','lounge.py','section.py','clearance.py'],'upholstery':['geometry.py','light.py','field.py','lounge.py'],'keyed':['geometry.py','light.py','field.py','lounge.py'],'layout':['geometry.py','ride.py','panels.py'],'trim':['geometry.py','light.py','field.py','lounge.py'],'bounce':['geometry.py','light.py','field.py','lounge.py'],'ride':['geometry.py','clearance.py'],'lens':['geometry.py','light.py'],'fit':['geometry.py','light.py','field.py'],'audit':['geometry.py','clearance.py'],'check':['clearance.py'],'control':[],'geometry':['geometry.py'],'glass':['light.py'],'joint':['geometry.py','light.py'],
           'rig':['geometry.py','light.py','field.py'],'finish':['geometry.py','light.py','field.py','finish17.py']}
stage17,_,glass17=group17.partition('-')
chain17=changes17[stage17].copy()
if stage17 in ['ride','lens','fit','trim','bounce','upholstery','keyed']:
    chain17.insert(1,'ride.py')
source17=(root17/'scene11.py').read_text()
where17="if mode11 in ('joint','inside','detail','leather','mould'):"
assert source17.count(where17)==1
source17=source17.replace(where17,'stages11=stages11+chain17\n'+where17)
source17=source17.replace('variant=mode11,','variant=mode11,prism=group17,')
os.environ.update(BRAID_VARIANT='mould',FRONT_KPA='240',REAR_KPA='240')
exec(compile(source17,str(root17/'scene11.py'),'exec'))

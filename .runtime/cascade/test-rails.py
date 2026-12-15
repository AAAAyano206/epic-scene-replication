import pileup as p
import numpy as np
orig=p.world
def world(extras):
 xml,starts=orig(extras)
 ex=''.join(f'<exclude body1="{v.name}" body2="{v.name}.{end}.outer"/>' for v in extras for end in ('bow','aft'))
 return xml.replace('</mujoco>','<contact>'+ex+'</contact></mujoco>'),starts
p.world=world
for factor in [1,1.6,2.5,3.4]:
 p.CRUSH_LAW['outer']['stiffness']=8e6*factor
 p.CRUSH_LAW['inner']['stiffness']=12e6*factor
 d,_=p.run()
 print('factor',factor,'crush',d['residual_crush_m'],'max_x',max(abs(q[0]) for row in d['stream'] for q in row.values()),flush=True)
 print([(round(e['at'],2),'/'.join(e['pair']),int(e['impulse']))for e in d['events'] if e['at']>5 and e['impulse']>4000],flush=True)

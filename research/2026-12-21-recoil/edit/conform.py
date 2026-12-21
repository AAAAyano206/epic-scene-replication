"""Lock the end of the uninterrupted crash to the release trigger and camera B."""
from sequence import *
import numpy as np
w=np.load(D/'solve/world.npz')
events=json.loads((D/'solve/report.json').read_text())['events']
release=events['release']
assert release%5==0
idx=release//5
offset=32
assert events['police_stopped'] < 5*(idx-offset-32)
hit=max(138,int(np.ceil((events['police_stopped']+65)/5)))
lead=idx-offset-hit
assert 28<=lead<=90
marks={k:round(events[e]/5)for k,e in [('contact','vault_police_contact'),('lift','police_lift'),('side','police_side'),('roof','roof_contact'),('inverted','police_inverted'),('stopped','police_stopped')]}
marks['ground']=[int(np.ceil((events[k]-release)/5))+offset for k in ('left_hook_ground','right_hook_ground')]
(D/'edit/impacts.json').write_text(json.dumps(marks,indent=2)+'\n')
lines=[]
for l in (T/'edit/cuts.tsv').read_text().splitlines():
 f=l.split('\t')
 if f[0]=='hit':
  f[1:5]=['recoil','impact-120','0',str(hit)]
  f[5:12]=['0','1','672','312','0','1','0']
  f[-1]='双车带着金库偏移，警车被挤翻，顶梁压溃，沿湿路滑到停稳。'
 if f[0]=='lead':f[4]=str(lead)
 if f[0]=='free':f[4]=str(min(114,(len(w['pos'])-1)//5-idx+offset))
 lines.append('\t'.join(f))
(D/'edit/cuts.tsv').write_text('\n'.join(lines)+'\n')
print(marks,hit,lead)

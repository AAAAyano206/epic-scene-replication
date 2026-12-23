"""Run the unmodified checks against the anchor, and contrast the two rewritten siblings."""
from pathlib import Path
import json,sys
D=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'g27-anchor/programs'))
from gate import check,get
E=D/'g29-fusion/evidence'
def run():
    decisions=[]
    for i in range(3,6):
        parent=get('g27-anchor','anchor',i)
        neutral,tyre=[get('g29-fusion',x,i)for x in ('neutral','tyre')]
        for name,a,b in [('parent-neutral',parent,neutral),('parent-tyre',parent,tyre),('neutral-tyre',neutral,tyre)]:
            veto,gain=check(a,b)
            decisions.append(dict(index=i,pair=name,veto=veto,impact_win=gain,baseline=a,current=b))
            print(i,name,veto,gain)
    data=dict(decisions=decisions,screen={k:all(not r['veto'] and r['impact_win'] for r in decisions
       if r['pair']==k)for k in ['parent-neutral','parent-tyre']},note='Prefix and roll pixel MAEs always reference the original anchor. Sibling comparison is diagnostic only.')
    (E/'gate.json').write_text(json.dumps(data,indent=1)+'\n')
if __name__=='__main__':run()

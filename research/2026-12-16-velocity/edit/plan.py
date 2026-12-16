"""Keep the 24 Hz programme clock. Edit camera coverage independently of the dialogue."""
import json
from pathlib import Path
d=Path(__file__).resolve().parent
root=d.parents[2];home=d.parent;old=home.parent/'2026-12-16-contact'
raw=json.loads((old/'assembly/guard-edit.json').read_text())
notes=json.loads((old/'assembly/shot-notes.json').read_text())
cuts={}
def base(n,first=0,length=None):
    a=raw[n-1].copy();full=a['frames'];length=length or full-first
    start=round(first*a['count']/full);end=round((first+length)*a['count']/full)
    assert 0<=first<first+length<=full
    a.update(beat=notes.get(str(n),a.get('beat')),frames=length,first=a['first']+start,count=end-start)
    return a
def orig(n,off=0,length=None,**edits):
    a=base(n,off,length)
    a.update(edits)
    return a
def take(name,first,frames,beat,top=70,grade=0,count=None,**extra):
    src=home/'takes'/(name+'.mp4')
    return dict(take=name,first=first,frames=frames,count=count or frames,source=str(src.relative_to(root)),width=1344,height=630,top=top,left=0,flip=False,grade=grade,kind='x',beat=beat) | extra
def change(n,*entries):
    assert sum(x['frames'] for x in entries)==raw[n-1]['frames'],(n,[r['frames'] for r in entries])
    cuts[n]=entries
def perform():
    # Interrupt the long parallel tracking views, keep the overtakes and the stunt in order.
    follow={2,5,19,25,26,27,28,29,30,32,33,34,35,36,38,39,41,42,43,45,47,48,50,51,52,53,55,56,59,60,61,62,63,66,73,75,76,78,79,80,83,84,86,87,88,89,91,94,95,97,98,99,100,101,102,103,106}
    styles={25:'wheel',26:'pass',34:'wheel',36:'pass',41:'pass',42:'wide',43:'wide',48:'pass',50:'pass',55:'pass',59:'wide',66:'pass',73:'pass',78:'impact',84:'pass',86:'pass',87:'follow',88:'pass',89:'impact',95:'pass',97:'wheel',100:'pass',101:'wide',103:'wide'}
    power={2:.9,5:1.23,25:1.2,26:1.22,27:1.0,29:.68,33:1.12,35:.72,36:1.25,38:1.16,41:1.34,42:1.23,43:1.12,47:1.14,48:1.24,50:1.19,51:1.08,52:1.17,53:1.2,55:1.18,59:.95,61:1.15,63:1.19,66:1.05,73:1.14,75:1.18,76:1.05,78:1.15,79:1.23,80:1.2,83:1.14,84:1.3,86:1.25,87:1.32,88:1.41,89:1.18,91:1.06,95:1.23,97:1.27,100:1.3,101:1.1,106:.5}
    # Frame, lateral kick px, vertical kick px, roll degrees, shock decay in frames
    events={5:[[22,4,6,.14,2]],25:[[6,2,4,.08,3]],26:[[9,-5,3,-.10,3]],27:[[11,2,3,.12,2.8]],
        32:[[25,5,2,-.12,3]],36:[[34,-4,4,-.09,3]],41:[[9,-9,6,-.16,3.2]],48:[[27,-5,3,-.11,3]],
        50:[[36,6,5,-.12,3]],55:[[44,-6,4,-.13,2.6]],59:[[28,-3,3,-.05,2.5]],
        78:[[35,8,5,.13,3.1],[60,-5,3,-.10,2.7]],84:[[32,-6,4,-.09,2.8]],
        86:[[20,-6,3,-.12,2.6]],87:[[24,4.5,2,.075,2.6],[36,1.75,1,.03,1.6]],
        88:[[14,11,6,.16,3.5]],89:[[19,-5,6,.12,2.9],[61,8,12,-.26,4.1],[103,6,10,.20,3.5],[129,-3,4,.08,3.1]],
        95:[[33,4,3,.1,2.4]],100:[[39,6,3,-.1,2.4]]}
    out=[]
    for n,source in enumerate(raw,1):
        t=source['at']
        for a in cuts.get(n,[base(n)]):
            mode=styles.get(n,'follow') if n in follow else 'lock'
            a.setdefault('style',mode)
            a.setdefault('power',power.get(n,1.0))
            a.setdefault('events',events.get(n,[]) if n not in cuts else [])
            a.update(orig=n,at=t,original=n not in cuts and n not in follow)
            if not a.get('beat'):raise ValueError(n)
            out.append(a);t+=a['frames']
        assert t==source['at']+source['frames']
    assert t==7200
    (d/'plan.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
    print(len(out),'shots',sum(a['frames']for a in out if not a['original']),'recompiled frames')
# coverage
if (d/'selects.py').exists():exec(compile((d/'selects.py').read_text(),'selects.py','exec'))
perform()

"""Fixed paired veto for the four-sample tree. Passing this alone never means approval."""
import json,sys,hashlib
from pathlib import Path
D=Path(__file__).resolve().parents[1];E=D/'evidence'
def read(name):return json.loads((E/(name+'-review.json')).read_text())['stats']
def rules(a,b):
    veto=[]
    for k in ['roll','impact','slide','wheel','vault','door','car']:
        if a[k] is None or b[k] is None:veto.append(k+'-not-measurable')
        elif b[k]>a[k]+.5:veto.append(k+'-drift')
    if b['texture']<.70:veto.append('loss-of-texture')
    if b['max_orange_air']>a['max_orange_air']+40:veto.append('inspect-airborne-orange')
    if b['visible_door_frames']<a['visible_door_frames']:veto.append('lower-door-coverage')
    return dict(veto=veto,impact_win=b['impact'] is not None and a['impact'] is not None and b['impact']<a['impact']-.25)
def main(groups):
    comparisons=[]
    for old,new in zip(groups,groups[1:]):
        pairs=[]
        for i in range(3):
            a=read(old+'-'+str(i));b=read(new+'-'+str(i))
            pairs.append(dict(seed=9652271+i,development=i==0,base=a,candidate=b,**rules(a,b)))
        passes=all(not p['veto'] and p['impact_win'] for p in pairs[1:])
        comparisons.append(dict(parent=old,child=new,pairs=pairs,automatic_screen=passes,accepted=False,
          reason='Independent visual and physical checks still required.' if passes else 'Insufficient paired improvement or hard veto.'))
    (E/('screen-'+groups[-1]+'.json')).write_text(json.dumps(comparisons,indent=2)+'\n')
    for c in comparisons:
        print(c['child'],c['automatic_screen'],[(r['candidate']['impact'],r['veto'])for r in c['pairs']])
if __name__=='__main__':main(sys.argv[1:])

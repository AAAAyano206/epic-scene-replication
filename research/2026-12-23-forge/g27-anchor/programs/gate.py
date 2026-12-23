"""Locked before sampling. There is no weighted compensation across objectives."""
from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parents[2]
def get(folder,name,i):return json.loads((D/folder/'evidence'/f'{name}-{i}-extra.json').read_text())['metrics']
def check(a,b):
    failures=[]
    for k in ('roll','impact','slide','wheel','vault','door','car'):
        if None in (a[k],b[k]) or b[k]>a[k]+.5:failures.append(k)
    if b['roll_mae']>1.: failures.append('roll-repaint')
    if b['prefix_mae']>.5:failures.append('precontact-change')
    if b['max_orange_air']>a['max_orange_air']+40:failures.append('air')
    if b['unsupported_peak']>max(24,a['unsupported_peak']):failures.append('outside-peak')
    if b['unsupported_total']>a['unsupported_total']+40:failures.append('outside-total')
    if b['supported_total']<a['supported_total']*.7:failures.append('lost-contact-warmth')
    if b['texture']<max(.70,a['texture']*.9):failures.append('soft')
    if b['reverse_p90']>a['reverse_p90']+.02:failures.append('new-edges')
    if b['flicker_proxy']>a['flicker_proxy']*1.10:failures.append('temporal')
    if b['visible_door_frames']<a['visible_door_frames']:failures.append('coverage')
    # No benefit for an unchanged parent. The original G20 promotion rule still applies.
    gain=b['impact']<a['impact']-.25 if None not in (a['impact'],b['impact']) else False
    return failures,gain
def run(folder,name):
    pairs=[]
    for i in range(6):
        a=get('g27-anchor','anchor',i);b=get(folder,name,i)
        losses,win=check(a,b)
        pairs.append(dict(index=i,seed=(9652271+i if i<3 else 9652971+i-3),stage='development' if i<3 else 'fresh',
            baseline=a,current=b,veto=losses,impact_win=win))
        print(i,losses,win,round(b['roll_mae'],3),a['unsupported_peak'],b['unsupported_peak'])
    out=dict(pairs=pairs,screen=all(not p['veto'] for p in pairs) and all(p['impact_win']for p in pairs[3:]),approved=False,
        rule_sha=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (D/folder/'evidence/gate.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':run(*sys.argv[1:])

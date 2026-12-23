"""Synchronized four-view exports. Run from the repository with group 27, 28 or 29."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'comparison'))
import panel
def clip(group,i):
    folder={'anchor':'g27-anchor','guard':'g28-guard','neutral':'g29-fusion','tyre':'g29-fusion'}
    return D/folder[group]/'outputs'/f'{group}-{i}.mp4'
def export(g,i):
    j=i+3
    if g==27:
        folder='g27-anchor'
        items=[(panel.B/'outputs/support.mp4','F    /   PHYSICS'),
              (D/'outputs'/f'joint-{i}.mp4',f'G22    /   {9652271+i}'),
              (clip('anchor',i),f'G27    /   {9652271+i}  REPEAT'),
              (clip('anchor',j),f'G27    /   {9652971+i}  NEW')]
    elif g==28:
        folder='g28-guard'
        items=[(clip(c,k),f'{label}    /   {seed}') for k,seed in [(i,9652271+i),(j,9652971+i)]
               for c,label in [('anchor','G27   PARENT'),('guard','G28   GUARD')]]
    else:
        assert g==29
        folder='g29-fusion'
        items=[(clip(c,j),f'{label}    /   {9652971+i}') for c,label in [
            ('anchor','G27   PARENT'),('guard','G28   GUARD'),('neutral','G29   NEUTRAL'),('tyre','G29   TYRE')]]
    panel.O=D/folder/'outputs'
    panel.panel('paired-'+str(i),items)
if __name__=='__main__':
    for i in range(3):export(int(sys.argv[1]),i)

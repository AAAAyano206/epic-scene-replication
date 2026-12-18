"""Extract normal-speed frames on the clock of the 120 Hz renders."""
from pathlib import Path
from rushes import film,h
from collections import Counter
import json,sys
w=h.parents[1]/'.runtime/harbor'
def branch(src,name,start,end):
    out=w/name;out.mkdir(exist_ok=True)
    assert start%5==end%5==0
    for k in range(start,end,5):
        inp=src/f'{k:04d}.jpg';f=out/f'{k//5:04d}.jpg'
        assert inp.is_file() and inp.stat().st_size>5000,inp
        if f.is_symlink():f.unlink()
        f.symlink_to(inp.resolve())
    return out
def main():
    out=w/'north-slow';out.mkdir(exist_ok=True)
    fix=json.loads((h/'evidence/guide.json').read_text())['changed_frames']
    counts=Counter()
    for k in range(6120,7680):
        source='north-repair' if k in fix else 'north-a' if k<6920 else 'north-b' if k<7200 else 'north-exit'
        f=out/f'{k}.jpg';raw=w/source/f.name
        assert raw.is_file() and raw.stat().st_size>5000,raw
        if f.is_symlink():f.unlink()
        f.symlink_to(raw.resolve())
        counts[source]+=1
    print(counts,flush=True)
    d=branch(out,'hero-north',6120,7680)
    film(d,'harbor-action',1224,1536,24,w/'editorial/conform/harbor-64.wav',51)
    film(out,'harbor-slow',6120,7680,120)
    film(out,'double-hit',6720,7200,120)
def checks():
    for template,src,a,b in [('port','check-day',5520,5760),('bend','check-bend',3840,4320),('linked','check-linked',2220,3060),('night','check-night',5520,5760)]:
        d=branch(w/src,'plate-'+template,a,b)
        film(d,template,a//5,b//5,24,w/'editorial/conform/harbor-64.wav',a/120)
        film(w/src,template+'-slow',a,b,120)
if __name__=='__main__':(main if sys.argv[1]=='action' else checks)()

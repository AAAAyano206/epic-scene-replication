"""Post-hoc branch C. Change a single term in B if the pilot lost the part signal."""
from pathlib import Path
import difflib, hashlib, json, statistics
Q=Path(__file__).resolve().parents[1]
D=Q.parent
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run():
    # Direction strength is calibrated only on the three development pairs.
    # The VAE mixes space and time. This is deliberately a diagnostic arm:
    # ask what a direct constraint costs before attempting further optimization.
    a=D/'g41-bridge/evidence/bridge-transfer.json'
    pilot=json.loads(a.read_text())
    rows=pilot['runs'][:3]
    assert [r['seed']for r in rows]==[9652971,9652972,9652973]
    target=pilot['light']['projection']
    ratio=statistics.median(r['projection']for r in rows)/target
    assert ratio<.1
    gain=round(max(.35,min(.96,1.-ratio)),5)
    old=Q/'programs/retain.py'
    data=old.read_text()
    needle=' desired=clean+schedule*delta\n'
    assert data.count(needle)==1
    op=""" # Anchor the new, lit assembly directly in clean prediction space.
 # Avoid roll timing by clock alone. Verify actual visible geometry as well.
 metal=(gear*2.8).clamp(0.,1.)*(1.-old)*(1.-memory)
 eligible=(tau>=8)&(tau<=12)&(contact<.003)&(old<.05)&support
 alpha=(GAIN*metal.clamp(0.,1.)*eligible).float()
 desired=desired+alpha*(ref-desired)
 emit(log,event='direct',step=step,cover=int((alpha>0).sum()),peak=float(alpha.max()),
      added=float((alpha*(ref-clean-schedule*delta)).square().mean().sqrt()))
""".replace('GAIN',str(gain))
    data=data.replace(needle,needle+op)
    out=Q/'programs/direct.py'
    compile(data,str(out),'exec')
    out.write_text(data)
    diff=difflib.unified_diff(old.read_text().splitlines(True),data.splitlines(True),old.name,out.name,n=0)
    (Q/'programs/direct.diff').write_text(''.join(diff))
    info=dict(pilot=digest(a),dev_ratio=ratio,seeds=[r['seed']for r in rows],
              source=digest(old),module=digest(out),gain=gain,operator='direct-visible-assembly',
              fields=digest(D/'g41-bridge/evidence/fields.npz'),designed_after_pilot=True)
    (Q/'evidence/direct-revision.json').write_text(json.dumps(info,indent=1)+'\n')
if __name__=='__main__':run()

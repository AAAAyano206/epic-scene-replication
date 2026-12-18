"""Roll the chase bed and independent voices against the accepted collision timings."""
from pathlib import Path
import sys,json,os
h=Path(__file__).resolve().parents[1]
f=h/'editorial/soundtrack.py'
s=f.read_text()
# Leave the old conform available for the previously published excerpts.
first,second=56.533333333333,58.904166666667
sys.argv=[str(f),'--first',str(first),'--second',str(second)]
events=json.loads((h/'evidence/pursuers.json').read_text())['events']
times=[round(82+r['t']-102/24,5) for r in events if r['impulse']>7000]
assert len(times)==3,times
def edit(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
edit("D=D/'conform'","D=D/'premiere'")
edit("W=W/'conform'","W=W/'premiere'")
edit("(87.85,-.52,.65),(90.4,.4,.48)",f"({times[0]},-.37,.93),({times[1]},.02,.72),({times[2]},.52,.82),(126.81,-.07,.37)")
edit("(87.97,-.52),(90.57,.4)",f"({times[0]+.06},-.36),({times[2]+.13},.49)")
edit("(T1,.05,1.16),(T2,.58,1.26)", "(T1,.05,1.16),(272.11,.51,.66),(272.77,.74,.46),(T2,-.38,1.26)")
edit("84.5,95.4,110,125,134.8","84.5,95.4,110,119.3,120.05,124.38,125.12,126.04,134.8")
edit("(133.2,-.6,.63)","(116.92,.44,.39)")
edit("(T2+.69,.1,.62),(T2+1.24,.67,.81),(T2+1.89,-.1,.49),(T2+2.32,.54,.35)","(T2+1.33,.08,.7),(T2+1.73,.12,.54),(T2+2.37,.16,.34)")
edit("(T2+.15,.62),(T2+1.27,.66)","(T2+.13,-.31),(T2+1.29,.19)")
edit("(146.7,.57,.42),(159.4,.4,.53),","")
edit("(146.85,.6),","")
edit("139,151.1,155.5,161.1","139,146.65,151.1,155.5,159.9,161.1")
edit("136,158,175.6","136,150.89,175.6")
exec(compile(s,str(f),'exec'),dict(__name__='__main__',__file__=str(f)))
sys.path.insert(0,str(h/'radio'))
import mix
mix.A=mix.A.parent/'premiere'
mix.main(300,h/'radio/audio/raw')

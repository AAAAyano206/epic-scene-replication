"""Audit post-guide geometry, retained hitch positions, and retake replacement."""
from leadfloor import windows
from pathlib import Path
import shutil,json,sys
D=Path(__file__).resolve().parents[1]
Q=D.parents[1]/'.runtime/forge'
def audit(tag):
    p=Q/tag/'daily.log'
    rows=[]
    with p.open(errors='replace')as src:
        for line in src:
            if line.startswith('CLEARANCE '):
                _,i,old,new,h,e,dl=line.split()
                rows.append([int(i),int(old),int(new),float(h),float(e),float(dl)])
    rows.sort()
    assert len({r[0] for r in rows})==len(rows)
    step=5 if tag in ('groundside','witness')else 1
    selected=[i for l,h,_ in windows for i in range(l,h+1) if i%step==0 and (tag!='groundside' or i>=7020)]
    assert [r[0] for r in rows]==selected,(len(rows),len(selected))
    flags=[r for r in rows if r[2] or r[4] or r[3]<.039]
    assert not flags,flags
    info=dict(camera=tag,frames=len(rows),before=sum(r[1]>0 for r in rows),after=sum(r[2]>0 for r in rows),
              maximum_extra_length_m=max(r[-1]for r in rows),minimum_z_m=min(r[3]for r in rows),
              maximum_end_error_m=max(r[4]for r in rows))
    print(info)
    (D/'evidence'/('clearance-'+tag+'.json')).write_text(json.dumps({**info,'samples':rows},indent=1)+'\n')
    return rows

if __name__=='__main__':
    for tag in sys.argv[1:]:
        rows=audit(tag)
        if tag!='restrike':continue
        for i,*_ in rows:
            for relative in (f'{i}.jpg',f'depth/z{i}.png'):
                old=Q/'rushes'/relative
                keep=Q/'uncorrected'/relative
                keep.parent.mkdir(exist_ok=True,parents=True)
                if not keep.exists():shutil.copy2(old,keep)
                shutil.copy2(Q/tag/relative,old)

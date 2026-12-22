"""Compare each take with the common G10 guide preview. No additional generation."""
from audit import D,P,names,read,put,sha
import sys, numpy as np
from pathlib import Path
sys.path.insert(0,str(P))
from motion import score
def run(stage,guide_grid,output_grids):
    root=D/stage
    inp=P/'guides/plain-in.mp4'
    ref=read(P/'evidence/plain-in-flow.json')
    assert sha(inp)==ref['source_hash']
    baseline=np.load(guide_grid)['grid'].astype('f')/32
    windows=read(P/'evidence/trajectory.json')['windows']
    report=dict(windows=windows,source=sha(inp),field=sha(guide_grid),weights=ref['weight_hash'])
    for n in names[stage]:
        meta=read(root/'evidence'/(n+'-flow.json'))
        assert meta['source_hash']==sha(root/'outputs'/(n+'.mp4')) and meta['weight_hash']==ref['weight_hash']
        flow=output_grids/(n+'-flow.npz')
        assert read(root/'evidence'/(n+'-probe.json'))['flow_sha256']==sha(flow)
        actual=np.load(flow)['grid'].astype('f')/32
        assert actual.shape==baseline.shape==(95,2,104,224,2)
        report[n]={k:score(baseline,actual,w) for k,w in windows.items()}
        print(n,[s['median_p50_p90'][0] if s['valid'] else None for s in report[n].values()])
    put(root/'evidence/trajectory.json',report)
if __name__=='__main__':run(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))

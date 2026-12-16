"""Check weight drift, in-plane grain scale, actual launch and road intersection."""
import sys, json
import numpy as np
from pathlib import Path
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'structure'))
from glass import Glass
g=Glass(base);m=g._data
p=g._micro_parent;begin=m['side_piece_release_frame'][p];valid=begin>=0
r=begin+g._micro_delay
q=m['side_piece_vertices_world'][r[:,None],p[:,None],g._micro_local].astype(float)
old=m['micro_barycentric'].astype(float)@q
def measure(t):
    a=np.linalg.norm(t[valid,0]-t[valid,1],axis=1)*1000
    return {str(what):float(value)for what,value in zip(['p10','median','p95','max'],np.percentile(a,[10,50,95,100]))}
result=dict(released=int(valid.sum()),old_edge_mm=measure(old),final_edge_mm=measure(g._launch_tri),
            peak_time_in_flight=float(g._landing[valid].max()),
            vertex_counts_by_frame={str(i):len(g.mesh(i))for i in [0,125,300,1113,1124,1131,1170,1240,1402,1497,2149]})
# Before and after touchdown x varies monotonically with travel. Test both endpoints.
x=g._origin[valid,0];end=x+g._departure[valid,0]*(g._landing[valid]+.67/5.2)
envelope=np.concatenate((x,end))
result['released_centre_x_bounds_m']=[float(envelope.min()),float(envelope.max())]
assert envelope.min()>-8.035 and envelope.max()<4.365
assert result['final_edge_mm']['p95']<20. and result['released']==28288
assert max(result['vertex_counts_by_frame'].values())<310000
(base/'evidence/grains.json').write_text(json.dumps(result,indent=2)+'\n')
print(result)

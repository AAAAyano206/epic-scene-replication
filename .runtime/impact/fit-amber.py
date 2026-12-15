from sequence import TMP
from panel_check import *
def delta(group,step):
    d=np.asarray(step,dtype='f')
    return [(n,m,p+d,lo+d,hi+d) for n,m,p,lo,hi in group]
def solve(a,b):
    hits=measure(a,b)
    if hits:
        low=-.24
        high=0
        if measure(delta(a,[0,low,0]),b): return -.99, hits
    else:
        low=0.
        high=.78
        if not measure(delta(a,[0,high,0]),b): return .99, {}
    for _ in range(7):
        u=(low+high)*.5
        if measure(delta(a,[0,u,0]),b): high=u
        else: low=u
    return round(low,4),hits
bpy.ops.wm.open_mainfile(filepath=str(OUT / "breakaway-final.blend"))
s=bpy.context.scene
result={}
for f in [185,186,187,188,189,190,191]:
    s.frame_set(f+1); g=bpy.context.evaluated_depsgraph_get()
    d={k:triangles(bpy.data.objects['Drive.'+k],g) for k in (['black','silver','bus'] if f<160 else ['amber','black'])}
    for a,b in ([('black','silver'),('silver','bus')] if f<160 else [('amber','black')]):
        if b=='bus' and f<143: continue
        value,parts=solve(d[a],d[b])
        k='%03d %s %s'%(f,a,b)
        print(k,value,list(parts.keys())[:2],flush=True)
        result[k]=dict(shift=value,hits=parts)
(TMP/'amber-separation.json').write_text(json.dumps(result))

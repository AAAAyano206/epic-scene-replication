"""Compile sparse intra-frame graph constraints from real failed movies and online research metadata."""
from pathlib import Path
import numpy as np, sys, json, hashlib, runpy
from literature import search
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'worker'))
from measure import flow_at
tracks=runpy.run_path(str(D/'g6/memory-map.py'))['tracks']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
CODES=['wheel_structure_continuity','rear_identity_continuity','roof_contact_readability','old_damage_continuity']
def measure(path,points,f):
    grid=np.load(path,allow_pickle=False)['grid'].astype('f')/32
    assert grid.shape==(95,2,104,224,2)
    delta=[]
    for i,frame in enumerate(f):
        a=(points[i]+.5)*16-[.5,72.5]
        m=grid[min(frame,94)]
        v=flow_at(m[0],a)
        error=np.linalg.norm(v+flow_at(m[1],a+v),axis=-1)
        delta.append(np.column_stack((v,error)))
    return np.array(delta)
def edges(pts,vis,states,f,load,damage,roll,topology):
    occ=np.load(D/'geometry/occlusion.npz')
    s=occ['edge_score'][f];radius=occ['wheel_radius_px'][f]/16
    for i in range(6,28):
        # Each visible wheel gets an independent local hub-to-rim graph.
        for j in range(4):
            if vis[i,j]<.25:continue
            r=np.clip(radius[i,j]*.8,1.,3.)
            for d,axis in enumerate([[r,0],[0,r]]):
                yield (i,j,j,j*2+d,pts[i,j],pts[i,j]+axis,vis[i,j],0)
        for n,(j,k) in enumerate(topology):
            if j<4:continue
            valid=min(vis[i,j],vis[i,k],s[i,n])
            if valid<.25:continue
            part=1 if j<8 else 2 if j<22 else 3
            for dy in (-1,0,1):
                for dx in (-1,0,1):
                    u=np.array([dx,dy])
                    yield i,j,k,20+9*n+3*dy+dx,pts[i,j]+u,pts[i,k]+u,valid/(1.+.38*u@u),part
def construct(diag,flow,ref,inputs):
    pts,vis,states,f,load,damage,roll,topology=inputs
    metrics={p['code']:p for p in diag['ranked_problems']}
    P,Q,ids,risk,parts,where=[],[],[],[],[],[]
    for i,j,k,n,p,q,v,r in edges(*inputs):
        if r==3 and f[i]<47:continue
        if r==2 and load[i]>.30:continue
        cell=np.rint([p,q]).astype(int)
        if np.any(cell<0) or np.any(cell>=[84,48]) or np.array_equal(cell[0],cell[1]):continue
        def index(pt):return (i*48+pt[1])*84+pt[0]
        z=metrics[CODES[r]]
        error=np.linalg.norm(flow[i,j,:2]-ref[i,j,:2])
        reliability=1/(1+.12*flow[i,j,2]+.08*ref[i,j,2])
        critical=z['metrics'].get('worst_frames',[])
        peak=np.exp(-.5*(min((abs(f[i]-t) for t in critical),default=50)/6)**2)
        w=v*(.4+.6*reliability)*(.35+z['severity']/100)*(.58+.4*peak+.22*np.tanh(error/12))
        P.append(index(cell[0]));Q.append(index(cell[1]));where.append(i)
        ids.append((int(n),int(states[i,j]),int(round(damage[i]*25)) if r==2 else 0))
        risk.append(w);parts.append(r)
    groups={}
    for l,m in enumerate(ids):groups.setdefault(m,[]).append(l)
    peer=np.full((len(P),5),-1,dtype='i8')
    for l,m in enumerate(ids):
        j=where[l]
        near=sorted([k for k in groups[m] if where[k]!=j and abs(where[k]-j)<=6],key=lambda k:abs(where[k]-j))[:5]
        peer[l,:len(near)]=near
    risk=np.array(risk,dtype='f')*((peer>=0).sum(1)>=2)
    assert np.count_nonzero(risk)>30
    return dict(a=np.array(P),b=np.array(Q),peer=peer,risk=risk.astype('f'),part=np.array(parts))
def generate(diag,prior,lit,arrays):
    # Build an expression from signed innovations, reliability and the root diagnosis.
    top=[x['code'] for x in diag['ranked_problems'] if x['code'] in CODES]
    base={x['code']:x['severity'] for x in prior['ranked_problems']}
    cases={x['code']:x for x in diag['ranked_problems']}
    support=[p['url'] for p in lit['ranked'] if 'self-similar' in p['terms'] and 'structure' in p['terms']]
    lines=[];meta={}
    for code in top:
        k=CODES.index(code);z=cases[code];severity=z['severity']
        if not (arrays['risk'][arrays['part']==k]>0).any():continue
        cover=z['metrics'].get('coverage',0)
        loss='(actual-consensus)'
        # Unreliable visible motion needs a within-frame anchor from the guide.
        if support and cover<.9:
            t=round(float(np.clip(.55-.43*cover,.16,.55)),5)
            loss=f'({1-t:.5f}*(actual-consensus)+{t:.5f}*(actual-source))'
        if severity>base[code]+1.0:
            loss=f'torch.tanh(2*{loss})*.5'
        if severity>=65:
            loss=f'({loss}*(1+.4*spread))'
        w=round(.39+.48*severity/100,5)
        lines.append(f'    error = error + (bank["part"]=={k}) * {w} * {loss}')
        meta[code]=dict(coverage=cover,expression=loss,weight=w)
    assert lines
    code=(D/'g7/operator.txt').read_text().replace('    # GENERATED', '\n'.join(lines))
    compile(code,'graph','exec')
    return code,meta,support
def main(run,candidate,base,flowdir,dest,cache,trial=False):
    inputs=tracks();pts,_,_,f,*_=inputs
    ev=D/run/'evidence'
    diag=read(ev/(candidate+'-diagnosis.json'));prior=read(ev/(base+'-diagnosis.json'))
    path=flowdir/(candidate+'-flow.npz')
    assert sha(path)==read(ev/(candidate+'-probe.json'))['flow_sha256']
    assert sha(D/run/'outputs'/(candidate+'.mp4'))==diag['media']['sha256']
    if not trial:
        assert not read(ev/'decision.json')['candidate_for_visual_review']
        jobs=read(ev/'jobs.json')
        assert jobs[candidate]['output']==diag['media']['sha256'] and len(jobs[candidate]['internal'])==14
    assert read(D/'g6/evidence/guide-flow.json')['source_hash']==sha(D.parent/'2026-12-22-keelson/inputs/held.mp4')
    guide=flowdir/'guide-flow.npz'
    m=measure(path,pts,f);g=measure(guide,pts,f)
    lit=search(diag,cache)
    arrays=construct(diag,m,g,inputs)
    code,by_part,sources=generate(diag,prior,lit,arrays)
    assert sources, 'No matching structural source'
    dest.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(dest/'adapt.state.npz',**arrays)
    (dest/'adapt.py').write_text(code)
    write(dest/'search.json',lit)
    summary=dict(video=diag['media']['sha256'],flow=sha(path),guide=sha(guide),trigger=lit['trigger'],sources=sources,
        generated=sha(dest/'adapt.py'),state=sha(dest/'adapt.state.npz'),clauses=by_part,
        active_by_part=np.histogram(arrays['part'][arrays['risk']>0],[0,1,2,3,4])[0].tolist())
    print(summary['active_by_part'],summary['generated'][:12])
    write(dest/'construction.json',summary)
if __name__=='__main__':
    main('g6','memory','baseline',Path(sys.argv[1]),D/'g7/programs',Path(sys.argv[2]))

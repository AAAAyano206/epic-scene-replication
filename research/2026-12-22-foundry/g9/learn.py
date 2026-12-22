"""G9 point-neighbourhood risk regression and a separate quasistatic reliability prior."""
from pathlib import Path
import sys, json, hashlib, argparse
import numpy as np
HERE=Path(__file__).resolve().parent
F=HERE.parent
R=F.parent/'2026-12-22-rsi/g1'
K=F.parent/'2026-12-22-keelson'
sys.path[:0]=[str(F/'evolve'),str(F/'worker')]
import cv2 as cv
from fields import build
from camera import adjust
from measure import flow_at
cv.setNumThreads(1)
PARTS=('wheels','rear','roof','old_door')
GROUPS=[slice(0,4),slice(4,8),slice(8,22),slice(22,29)]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,obj):p.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
def static_prior():
    # NHTSA ESV 05-0279-O Table 4. Dimensionless derived ratios, training rows
    # Focus, Cavalier, Impala, Forester, Xterra, Element, Expedition, Tacoma, F-150, Express.
    # No media, reports or raw recordings are bundled.
    x=np.array([32891/11347,37352/13215,48443/15074,66136/13744,53359/15421,
                69392/15456,57369/24090,37039/13767,52136/18059,57661/28169])
    y=np.array([31399/11347,34946/13215,47591/15074,*x[3:]])
    slope=float(x@y/(x@x))
    spread=float((y/x).std(ddof=1))
    # Held-out Taurus does not tune the downstream gate.
    obs=30109/43000
    return dict(train_count=len(x),slope=slope,ratio_sd=spread,holdout_model='2001 Ford Taurus',
                observed_ratio=obs,absolute_error=abs(obs-slope),forecast_pass=bool(abs(obs-slope)<=.10),
                prior_discount=1-slope+spread,source='https://www-nrd.nhtsa.dot.gov/pdf/ESV/Proceedings/19/05-0279-O.pdf#page=11')
def inputs():
    _,uv,marks=build()
    uv=adjust(uv,marks)
    oc=np.load(F/'geometry/occlusion.npz',allow_pickle=False)
    vis=oc['score'].clip(0,1)
    geom=np.load(F/'geometry/target.npz',allow_pickle=False)
    ph=np.genfromtxt(K/'evidence/phase.csv',delimiter=',',names=True)[:96]
    st=np.genfromtxt(R/'inputs/load/control.csv',delimiter=',',names=True)[:96]
    h=np.genfromtxt(K/'physics/hold-surface.csv',delimiter=',',names=True)
    assert np.array_equal(geom['physics_tick'],st['tick']) and len(st)==96
    # Upper envelope, a proxy for retained deformation. It only affects the
    # relevant component, regardless of transient reaction on the other side.
    hist=np.maximum.accumulate(np.stack([np.zeros(len(h)),h['lower_rear_deformation_m'],
        h['roof_deformation_m'],h['side_deformation_m']],axis=1),axis=0)
    hist=hist[geom['physics_tick'].astype(int)]
    load=st['load_index'].clip(0,1)
    speed=ph['speed_m_s']
    angle=np.deg2rad(ph['roll_deg'])
    def forward(x):return np.diff(x,axis=0,append=x[-1:])
    features=[]
    for i,g in enumerate(GROUPS):
        group=uv[:,g]
        dxy=forward(group)
        motion=np.median(np.linalg.norm(dxy,axis=2),axis=1)
        relative=np.median(np.linalg.norm(dxy-np.median(dxy,axis=1,keepdims=True),axis=2),axis=1)
        # Exogenous input only, never a label, seed, image or frame number.
        features.append(np.column_stack([np.ones(96),np.broadcast_to(np.eye(4)[i,1:],(96,3)),
           np.log1p(motion),np.log1p(relative),np.abs(forward(angle)),np.cos(angle),np.sin(angle),
           np.log1p(np.abs(forward(speed))),vis[:,g].mean(1),np.abs(forward(vis[:,g])).mean(1),
           np.log1p(1000*np.maximum(forward(hist[:,i]),0)),load*(i==2),np.log1p(1000*hist[:,i])]))
    return uv,vis,np.stack(features,axis=1),hist,load
def targets(uv,vis,cache):
    # The prediction target measures local motion instability. It cannot certify identity.
    result=[];sources=[]
    dx,dy=np.meshgrid(np.arange(-12,13,6),np.arange(-12,13,6))
    offsets=np.column_stack([dx.ravel(),dy.ravel()])
    for name in ('p0','p1','p2'):
        win=R/'evidence'
        receipt=read(win/(name+'-probe.json'))
        path=cache/(name+'-flow.npz')
        assert sha(path)==receipt['flow_sha256']
        assert sha(R/'outputs'/(name+'.mp4'))==receipt['sha256']
        sources.append(dict(name=name,seed=read(win/(name+'-settings.json'))['seed'],
                          flow=sha(path),video=receipt['sha256']))
        a=np.load(path,allow_pickle=False)['grid'].astype('f')/32
        assert a.shape==(95,2,104,224,2)
        rows=[]
        for t,m in enumerate(a):
            pts=uv[t,:,None,:]+offsets[None]
            u=flow_at(m[0],pts.reshape(-1,2)).reshape(pts.shape)
            v=flow_at(m[1],(pts+u).reshape(-1,2)).reshape(pts.shape)
            err=np.linalg.norm(u+v,axis=2)
            dev=np.linalg.norm(u-np.median(u,axis=1,keepdims=True),axis=2)
            # Reversible-flow inconsistency plus spatial variation around each anchor.
            score=(.6*np.minimum(err/2.5,1)+.4*np.minimum(dev/5,1)).mean(1)
            rows.append([np.average(score[g],weights=.1+vis[t,g]) for g in GROUPS])
        result.append(rows)
    assert len({x['seed'] for x in sources})==3
    np.savez_compressed(HERE/'programs/risk-labels.npz',labels=np.array(result,dtype='f'))
    write(HERE/'programs/training-inputs.json',sources)
def fit(features,labels):
    mask=(np.arange(95)<37)|(np.arange(95)>=48)
    X=features[:95][mask].reshape(-1,features.shape[-1])
    y=labels[:2,mask].mean(0).reshape(-1)
    mu=X.mean(0);mu[0]=0
    std=X.std(0);std[std<1e-7]=1
    X=(X-mu)/std
    penalty=8*np.eye(X.shape[1]);penalty[0,0]=0
    beta=np.linalg.solve(X.T@X+penalty,X.T@y)
    pred=np.clip((features-mu)/std@beta,0,1)
    avg=labels[:2,mask].mean((0,1))
    def evaluate(s):
        bench=np.abs(labels[2,s]-avg)
        e=np.abs(labels[2,s]-pred[:95][s])
        return dict(interval_count=len(bench),constant_mae=float(bench.mean()),
             model_mae=float(e.mean()),per_part_model=e.mean(0).tolist(),per_part_constant=bench.mean(0).tolist())
    return pred,dict(beta=beta,mean=mu,scale=std),dict(train_intervals_per_seed=int(mask.sum()),
        full=evaluate(slice(0,95)),landing=evaluate(slice(38,47)))
def gate(pred,hist,load,discount):
    # Read the immediately preceding 1/24 s interval of the same part only.
    growth=np.maximum(0,np.diff(hist,axis=0,prepend=hist[:1]))
    release=1-.91*(1-np.exp(-growth/.018))
    # Uncalibrated control law, not a force estimate. Occupancy/visibility
    # are handled again by the actual attention graph.
    gate=(.26+.70*np.sqrt(pred))*release
    gate[:,2]*=(1-discount*load)
    return gate.clip(0,1)
def train(root):
    uv,vis,features,hist,load=inputs()
    if root:targets(uv,vis,root)
    labels=np.load(HERE/'programs/risk-labels.npz',allow_pickle=False)['labels']
    pred,fit_state,report=fit(features,labels)
    prior=static_prior()
    strength=gate(pred,hist,load,prior['prior_discount'])
    assert np.isfinite(strength).all() and strength.shape==(96,4) and 0<=strength.min()<=strength.max()<=1
    assert np.all(np.diff(hist,axis=0)>=0) and np.ptp(hist[47:],axis=0).max()<1e-7
    model=HERE/'programs/learned.npz'
    np.savez_compressed(model,strength=strength.astype('f'),risk=pred.astype('f'),history=hist,load=load,**fit_state)
    report.update(static_prior=prior,columns=PARTS,learner_pass=bool(all(report[k]['model_mae']<report[k]['constant_mae'] for k in ('landing','full'))),
           model_sha=sha(model),discount_max_effect=float((gate(pred,hist,load,0)-strength).max()),
           strength_range=[strength.min(0).tolist(),strength.max(0).tolist()])
    write(HERE/'programs/training.json',report)
    np.savetxt(HERE/'programs/weights.csv',np.column_stack([np.arange(96),strength,load,hist[:,2:]]),
                delimiter=',',header='frame,wheels,rear,roof,old_door,load,roof_history_m,door_history_m',comments='',fmt='%.6f')
    print(json.dumps(report,indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--flow-cache',type=Path)
    train(ap.parse_args().flow_cache)

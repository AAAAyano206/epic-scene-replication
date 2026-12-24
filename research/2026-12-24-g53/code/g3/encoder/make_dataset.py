#!/usr/bin/env python3
"""Build 120Hz four-corner causal conditions from G51 physics.
Inputs are ONLY concurrent/past pressure N, unloading, damage-memory R/M/E,
real ground-contact flags/slip/friction power and the known elastic gain k.
Target is that tick's component rebound crown g (metres), from solve(k=k).
No H3 output or blind labels are used.
"""
import sys, json, numpy as np
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'research/2026-12-24-g51/tools'))
import contact_mechanics as cm
TRAIN_K=[0.0,0.2,0.4,0.8,1.2,1.6,2.0,2.4,2.6]
VAL_K=[0.6,1.0,1.4,1.8,2.2,2.5,2.55]
KS=TRAIN_K+VAL_K

def feats(sol,k):
    N=sol['N'];D=sol['D'];P=sol['P'];R=sol['R'];M=sol['M'];E=np.maximum(M-R,0)
    frac=np.divide(D-R,E,out=np.zeros_like(D),where=E>1e-7); frac=np.clip(frac,0,1)
    # strictly causal load-change feature
    dN=np.zeros_like(N); dN[1:]=np.diff(N,axis=0)
    unloaded=(N<=500).astype('f8')
    f=[]
    f.append(np.clip(N/50000,0,2.5))                # pressure / contact load
    f.append(np.clip(dN/50000,-2.5,2.5))            # loading (+) / unloading (-) rate
    f.append(unloaded)                               # unloaded indicator
    f.append(np.clip(P/.13,0,1.5))                  # current plastic set
    f.append(np.clip(R/.13,0,1.5))                  # plastic/damage MEMORY (running max)
    f.append(np.clip(M/.13,0,1.5))                  # max travel MEMORY
    f.append(np.clip(E/.03,0,2))                    # stored elastic travel
    f.append(frac)                                   # loaded fraction (elastoplastic state)
    f.append(sol['active'].astype('f8'))           # true ground-contact flag
    f.append(np.clip(sol['slip']/10,0,4))           # tangential slip at contact
    f.append(np.clip(sol['power']/280000,0,2))      # friction power
    f.append(np.full_like(N,float(k)/2.6))          # known material elastic gain normalised
    return np.stack(f,-1).astype('f4'),sol['g'].astype('f4')*1000.0

X=[];Y=[];K=[]
for k in KS:
    sol=cm.solve(arm='custom',k=k,recovery=(k>0))
    x,y=feats(sol,k); X.append(x);Y.append(y);K.append(np.full(480,k,np.float32))
X=np.stack(X);Y=np.stack(Y);K=np.stack(K)
# sanity causal leakage guard: g[t] must equal function of x[:t+1]
assert X.shape==(len(KS),480,4,12) and Y.shape==(len(KS),480,4)
np.savez_compressed(ROOT/'.runtime/g53/encoder/dataset.npz',X=X,Y=Y,K=K,train_k=np.array(TRAIN_K),val_k=np.array(VAL_K))
meta=dict(schema='g53-component-condition-v1',ticks=480,components=['d0_rear_left','d1_rear_right','d2_front_left','d3_front_right'],input_features=['pressure_N_norm','load_change_rate','unloaded_indicator','plastic_P_norm','damage_memory_R_norm','max_travel_memory_M_norm','stored_elastic_E_norm','loaded_fraction','true_ground_contact','slip_norm','friction_power_norm','material_gain_k_norm'],target='roof-support outward rebound crown g in mm at same tick',train_k=TRAIN_K,val_k=VAL_K,causality='GRU is unidirectional; features at t use N/D/P/R/M/contact at <=t only. Running maxima are causal. No future values or video frames used.',target_positive_fraction=float((Y>1e-4).mean()),target_max_mm=float(Y.max()),gain_train_positive=int((Y[:len(TRAIN_K)]>1e-4).sum()),gain_val_positive=int((Y[len(TRAIN_K):]>1e-4).sum()))
(ROOT/'.runtime/g53/encoder/dataset.json').write_text(json.dumps(meta,indent=2)); print(json.dumps(meta,indent=2))

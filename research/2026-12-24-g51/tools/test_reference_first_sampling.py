#!/usr/bin/env python3
"""Real arithmetic/contract test for G2 RFVW; exits 0 only if new inference guard works."""
import sys,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).parent)); from reference_first_sampling import winsorize_numpy,VERSION
rng=np.random.default_rng(7); x=rng.normal(size=(31,48,8)).astype('f4'); x[7,3]*=60; norms=np.linalg.norm(x,axis=-1); med=float(np.median(norms)); out,st=winsorize_numpy(x,3.0); on=np.linalg.norm(out,axis=-1)
assert st['clipped']==1 and st['max_norm']>st['cap']; assert on[7,3] <= st['cap']*1.00001
keep=on[7,3]<st['cap']; assert np.allclose(out[7,3],x[7,3]*st['cap']/norms[7,3],rtol=1e-5)
others=np.ones(x.shape[-1],bool); mask=norms <= med*3; assert np.allclose(out[mask],x[mask],rtol=1e-5); cos=float(np.dot(out[7,3],x[7,3])/(np.linalg.norm(out[7,3])*norms[7,3])); assert cos>0.99999
z=np.zeros((4,3,2),'f4'); zo,_=winsorize_numpy(z); assert np.array_equal(zo,z)
print(json.dumps({'version':VERSION,'old_median_norm':med,'old_max_norm':st['max_norm'],'new_max_norm':float(on.max()),'cap':st['cap'],'clipped_rows':st['clipped'],'direction_cosine_of_outlier_rows_before_after':cos,'ordinary_rows_bitwise_numerically_unchanged':float(np.abs(out[mask]-x[mask]).max()),'test':'PASS'}))

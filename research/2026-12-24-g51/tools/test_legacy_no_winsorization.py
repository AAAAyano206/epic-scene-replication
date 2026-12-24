#!/usr/bin/env python3
"""Old behavior counterexample: identity velocity guard leaves transient 60x norm outlier untouched. EV expected nonzero."""
import sys,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent)); from reference_first_sampling import winsorize_numpy
rng=np.random.default_rng(7); x=rng.normal(size=(31,48,8)).astype('f4'); x[7,3]*=60
old=x.copy(); med=float(np.median(np.linalg.norm(old,axis=-1))); cap=med*3.0
print(f'OLD identity output max norm {np.linalg.norm(old,axis=-1).max():.3f} vs robust cap {cap:.3f}')
assert np.linalg.norm(old,axis=-1).max() <= cap, 'FAIL old behavior: unsuppressed 60x transient velocity outlier'

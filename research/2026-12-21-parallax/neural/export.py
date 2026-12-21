"""Store generator parameters without executable pickle payloads."""
import torch,numpy as np
from pathlib import Path
for k in 'abcde':
 p=Path('neural')/(k+'.pt')
 state=torch.load(p,map_location='cpu',weights_only=True)
 np.savez_compressed(p.with_suffix('.npz'),limit=state['limit'],neutral=state.get('neutral',False),**{n:w.numpy() for n,w in state['weights'].items()})

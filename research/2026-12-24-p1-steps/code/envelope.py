"""Replay all base branch predictions outside the cabin during diffusion, before decode."""
from contextlib import contextmanager
from pathlib import Path
import copy,torch,torch.nn.functional as F
from PIL import Image
import numpy as np
import joint_control as jc
from runtime import render_jobs

def constrained(jobs):
    if len(jobs)!=1: raise ValueError('single angle only')
    new=jobs[0]
    first=copy.deepcopy(new)
    first['depth']=first['depth'].replace('rays-depth','yard-depth')
    first['out']=first['out'].replace('/sample/','/record/')
    mask=next(r['mask'] for r in new['regions'] if 'interior' in r['mask'])
    source=torch.from_numpy(np.array(Image.open(mask))).float()[None,None]/255
    allowed=F.avg_pool2d(F.max_pool2d(source,15,1,7),8,8).unsqueeze(2)
    saved=[]
    original=jc.sampling
    @contextmanager
    def both(model,branches,weight=None):
        record=not saved
        offset=0
        with original(model,branches,weight) as (sampler,calls):
            clone=sampler.clone()
            assert 'model_function_wrapper' not in clone.model_options
            def pred(apply,args):
                nonlocal offset
                y=apply(args['input'],args['timestep'],**args['c'])
                if record:saved.append((args['timestep'].cpu(),y.cpu()))
                else:
                    t,z=saved[offset]
                    assert torch.equal(t,args['timestep'].cpu()) and z.shape==y.shape
                    y=torch.lerp(z.to(y),y,allowed.to(y))
                offset+=1
                return y
            clone.model_options['model_function_wrapper']=pred
            yield clone,calls
            assert len(saved)==offset and offset==calls['depth'][0]
            print('window forwards',offset,'record' if record else 'intervene',flush=True)
    try:
        jc.sampling=both
        render_jobs([first,new])
    finally:
        jc.sampling=original

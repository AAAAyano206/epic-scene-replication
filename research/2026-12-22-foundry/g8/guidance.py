"""One request at a time. Consult the local experiment only, keep weights untouched."""
import os,runpy
from pathlib import Path
base=Path(__file__).resolve().parent
sampler=memory=None
def capture(stage):
 global sampler,memory
 if memory is not None: memory.close()
 sampler=memory=None
 path=base.parent/'clips'/(os.environ['GUIDE_DEVICE']+'.json')
 if path.is_file():
  sampler=runpy.run_path(str(base/'constraint.py'))
  sampler['capture'](stage)
  if (base/'intervention.py').is_file():
   memory=runpy.run_path(str(base/'intervention.py'))['setup'](path)
def begin(model,target,step):
 if memory is not None:memory.begin(model,target,step)
def constrain(*args):
 if sampler:sampler['constrain'](*args)
 if memory is not None and args[-2]+1==args[-1]:memory.close()

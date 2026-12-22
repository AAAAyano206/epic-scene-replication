"""One job at a time, load the test module from the private worktree."""
import os,runpy
from pathlib import Path
base=Path(__file__).resolve().parent
sampler=None
def capture(stage):
 global sampler
 sampler=None
 if (base.parent/'clips'/(os.environ['GUIDE_DEVICE']+'.json')).exists():
  sampler=runpy.run_path(str(base/'constraint.py'))
  sampler['capture'](stage)
def constrain(*args):
 if sampler:sampler['constrain'](*args)

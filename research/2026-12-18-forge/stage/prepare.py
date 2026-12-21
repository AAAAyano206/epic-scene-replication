"""Stage the locked feature clock in an isolated, reproducible tree."""
from pathlib import Path
import os,shutil,hashlib,json
F=Path(__file__).resolve().parents[1]
root=F.parents[1];Q=root/'.runtime/forge'
story=Q/'story'
P=F.parent/'2026-12-17-switchyard'
base=story/'research'/P.name
base.mkdir(parents=True,exist_ok=True)
def link(src,dest):
    if not dest.exists():dest.symlink_to(src)
for d in (root/'.runtime',root/'skills',root/'assets'):
    link(d,story/d.name)
for d in F.parent.glob('20*'):
    if d!=P:link(d,story/'research'/d.name)
for key in ('camera','impact','physics','stage','street','structure','vehicles','evidence','dlss','gaussian'):
    shutil.copytree(P/key,base/key,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.mp4'))
grit=F.parent/'2026-12-18-grit/solve'
for key in ('impact','physics','structure'):
    shutil.copytree(grit/key,base/key,dirs_exist_ok=True)
assert hashlib.sha256((base/'physics/state.npz').read_bytes()).hexdigest()==json.loads((grit/'validation.json').read_text())['artifacts']['state_sha256']
print('locked')

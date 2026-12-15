import subprocess,sys
sys.path.insert(0,'skills/harbor-city')
import h3_run as h
from pathlib import Path
h.LOGS=Path("research/2026-12-14-quayside/logs")
print(h.remote_preflight(),flush=True)
a=subprocess.run([*h.ssh_base(),"""cd ~/work/minimax-h3-deployment && grep -nE 'first_frame|last_frame|duration|frame.*mode' h3_bridge/bridge.py |head -42"""],capture_output=True,text=True,timeout=45)
print(a.returncode, a.stdout)

"""Discretionary boundaries from inspecting montage panels. Entries use zero-based input frames."""
import json,sys,numpy as np
from pathlib import Path
d=Path(sys.argv[1])
net={int(i):p for i,p in json.loads((d/'net.json').read_text()).items()}
drop={1661,2361,3153,3188,3807,3841,5716,5990,6040,7080,7093,9390,9970,10185,15032,15094,15321,15880,16127,18656,18838,19055}
add={2,3069,6128,12460}
cuts=[0]+sorted(set(net)-drop|add)+[20110]
(d/'final.json').write_text(json.dumps(cuts))
print(len(cuts)-1)

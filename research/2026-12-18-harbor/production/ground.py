"""Track vehicles through both landings. Use the first 332 unchanged exposures, without retiming."""
from rushes import film,h
from prints import w,branch
from pathlib import Path
import sys
first='witness' in sys.argv
final='release' in sys.argv
out=w/('touchdown' if first else 'released' if final else 'complete');out.mkdir(exist_ok=True)
for k in range(6120,7680):
    source='north-slow' if k<6452 else 'landing-a' if k<6860 else 'landing-b' if k<7270 else 'landing-c'
    if not first and k>=7025:source='above-a' if k<7355 else 'above-b'
    if final and k>=7229:source='gantry-a' if k<7455 else 'gantry-b'
    file=w/source/f'{k}.jpg'
    assert file.exists() and file.stat().st_size>5000,file
    dest=out/file.name
    if dest.is_symlink():dest.unlink()
    dest.symlink_to(file.resolve())
d=branch(out,'hero-low' if first else 'hero-ground' if final else 'hero-facade',6120,7680)
film(d,'low-landing' if first else 'ground-action' if final else 'facade-action',1224,1536,24,w/'editorial/conform/harbor-64.wav',51)
if final:
    film(out,'ground-slow',6120,7680,120)
    film(out,'ground-hit',6720,7500,120)

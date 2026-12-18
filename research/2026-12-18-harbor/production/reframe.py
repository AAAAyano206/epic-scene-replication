"""Replace the smooth camera excursion on a fixed world clock. Never change angle at the hits."""
from rushes import h,film
from prints import w,branch
from pathlib import Path
out=w/'near';out.mkdir(exist_ok=True)
for k in range(6120,7680):
    source=('near-a' if k<6960 else 'near-b') if 6452<=k<7466 else 'north-slow'
    file=w/source/f'{k}.jpg'
    assert file.exists() and file.stat().st_size>5000
    dest=out/file.name
    if dest.is_symlink():dest.unlink()
    dest.symlink_to(file.resolve())
d=branch(out,'hero-near',6120,7680)
film(d,'near-action',1224,1536,24,w/'editorial/conform/harbor-64.wav',51)
film(out,'near-hit',6720,7200,120)

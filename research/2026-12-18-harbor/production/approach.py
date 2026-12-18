"""Check the overlap and take the replacement west-lane camera from its first frame."""
from pathlib import Path
from rushes import h
w=h.parents[1]/'.runtime/harbor'
d=w/'plate-approach';d.mkdir(exist_ok=True)
for i in range(852,960):
    a=w/('plate-c' if i<902 else 'plate-west')/f'{i:04d}.jpg'
    assert a.is_file() and a.stat().st_size>5000,a
    f=d/a.name
    if f.is_symlink():f.unlink()
    f.symlink_to(a.resolve())

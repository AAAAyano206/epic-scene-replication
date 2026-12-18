"""Render the overhead move with shutter handles so it never blends with the outgoing camera."""
from pathlib import Path
W=Path(__file__).resolve().parents[3]/'.runtime/harbor'
out=W/'plate-mill';out.mkdir(exist_ok=True)
for f in sorted((W/'plate-mill-c').glob('*.jpg')):
    src=W/'plate-lift'/f.name if 876<=int(f.stem)<886 else f
    assert src.is_file()
    dest=out/f.name
    if dest.is_symlink():dest.unlink()
    dest.symlink_to(src.resolve())
assert len(list(out.glob('*.jpg')))==372

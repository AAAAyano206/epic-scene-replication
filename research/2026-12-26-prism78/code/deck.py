"""R78-R82 lossless image registry. No source photography in the outputs."""
from pathlib import Path
import json,sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root.parent/'2026-12-26-anchor71/code'))
import publish
publish.ROOT=root
data=Path(sys.argv[1])
for arg in sys.argv[2:]:
    source,tag,variants=arg.split(':')
    for street,suffix in [('arc',''),('lane','-lane')]:
        publish.add(data,source+street,tag+suffix,'main')
        if variants=='both':publish.add(data,source+street,tag+suffix+'-test','test')
publish.update()

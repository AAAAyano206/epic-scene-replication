"""Conform received and reviewed negatives one at a time. Non-blocking on later pickups."""
from finish import HERE,ROOT,RUNTIME,gfx_inventory,load_dialogue,subtitle_layer,source_probe,render_shot
from pathlib import Path
import json,sys
cache=RUNTIME/'shots';cache.mkdir(parents=True,exist_ok=True)
rows=json.loads((HERE/'edit.json').read_text())
dialogue=load_dialogue(HERE/'captions.tsv')
graphics=gfx_inventory(HERE/'gfx')
masks={i.text:subtitle_layer(i.text) for i in dialogue}
for n,r in enumerate(rows,1):
    src=ROOT/r['source']
    if not src.is_file() or (len(sys.argv)>1 and r['take'] not in sys.argv[1:]):continue
    if r['kind']=='debris' and not (HERE/'impact/comparison-weak.jpg').exists():continue
    dst,rep=render_shot(n,r,source_probe(src),dialogue,masks,graphics,cache)
    print(n,r['take'],rep['cache'],flush=True)

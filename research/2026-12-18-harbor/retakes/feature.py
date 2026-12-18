"""Prepare original long-form motion cues from the director's checked stills."""
from pathlib import Path
import json
D=Path(__file__).resolve().parent;H=D.parent
keys=json.loads((H/'casting/feature-frames.json').read_text())
queue=[]
for key,still in keys.items():
    if still=='new':continue
    src=H/'editorial/prompts'
    args=(src/(key+'.args')).read_text().split()
    (D/(key+'.args')).write_text(' '.join(args[:3]+[still])+'\n')
    text=(src/(key+'.txt')).read_text().strip()
    if key in ('h001','h007','h023','h034','h041','h052','h057','h063','h071'):
        text+=' Establish the geography at speed. Let buildings occlude distant vehicles. Do not add a second convoy.'
    (D/(key+'.txt')).write_text(text+'\n')
    queue.append(key)
assert len(queue)==70
(D/'selected.txt').write_text(' '.join(queue)+'\n')

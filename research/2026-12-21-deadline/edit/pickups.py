"""Record the changed motion prompt with each original anchor. All four keep their first still."""
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'prompts'
for i,(tag,base,seconds) in enumerate([('clear','pass',5),('secure','bridge',5),('haul','cash',4),('river','exit',5)]):
 assert (p/f'{tag}.txt').exists()
 seed=(p/f'{base}.args').read_text().split()[0]
 (p/f'{tag}.args').write_text(f'{seed} {619533+i} {seconds} {base}\n')

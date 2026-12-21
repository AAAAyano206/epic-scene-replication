"""Same first frame for the second view of the van, and new bridge and crash motion tests."""
from pathlib import Path
import shutil
P=Path(__file__).resolve().parents[1];D=P.parent/'2026-12-21-deadline';B=P.parent/'2026-12-21-crosshaul-recut'
for anchor,original in [('van',D/'stills/pass.png'),('aerial',B/'stills/span.png'),('contact',B/'stills/blast.png')]:
 shutil.copyfile(original,P/'stills'/(anchor+'.png'))
for name,seed,first,duration,prompt in [
 ('depart',941921,'van',5,'Smooth camera tracking right behind the single white and orange van as it drives down the avenue. The camera moves closer to the two closed back doors until they fill the frame. Maintain the exact rear doors, orange stripe, black bumper. Rear doors stay shut. Sharp details throughout, daylight with a fast shutter. No cuts.'),
 ('aerial',941922,'aerial',5,'Wide helicopter camera following the two trucks and the trailing vault along the straight suspension bridge. Rigid camera, same height. Keep the bridge stationary, constant pace. No lens changes, no transition. Crisp architectural detail and still river water.'),
 ('contact',941923,'contact',6,'The heavy steel vault HITS the police car hard from the side, tipping it over. The police car rolls sideways onto its roof with its four wheels in the air and then grinds along upside down on its crushed roof until it comes to a stop. Keep the entire police car visible all the way throughout. The camera stays wide and steady, the buildings and the elevated railroad stay exactly where they are. One clear continuous take without any cut.')]:
 stem={'van':(D,'pass'),'aerial':(B,'span'),'contact':(B,'blast')}[first]
 init=(stem[0]/'prompts'/(stem[1]+'.args')).read_text().split()[0]
 (P/'prompts'/(name+'.txt')).write_text(prompt+' No titles. No speech, no music.\n')
 (P/'prompts'/(name+'.args')).write_text(f'{init} {seed} {duration} {first}\n')

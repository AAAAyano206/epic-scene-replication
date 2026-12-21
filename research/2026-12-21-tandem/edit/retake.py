"""Further collision seeds after reviewing the flare in skid and the occlusion in trip."""
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'prompts'
for name,anchor,seed,duration,text in [
 ('tripod','skid',514201,5,'Wide documentary shot of a stunt viewed from the median of an empty city street. The huge steel box sideswipes the black and white police car. The car immediately tips to screen right, overturns onto its roof and slides upside down, coming to rest with all four wheels facing skyward. The box exits left. The whole car stays in full view throughout. Locked wide framing, sharp focus, dry lens. A single clear take at normal speed.'),
 ('median','contact',514202,5,'The police car takes a hard lateral hit from the sliding steel box to its side. The car rolls over sideways to the RIGHT in plain view. The roof buckles as the car lands upside down on the street. It skids on its roof, settles and stays in place upside down, wheels spinning. The camera slowly pulls back, keeping the whole car visible at all times and the vault at the left edge. One uninterrupted, steady wide shot, natural daylight, crisp detail.')]:
 pic=(P/(anchor+'.args')).read_text().split()[0]
 (P/(name+'.args')).write_text(f'{pic} {seed} {duration} {anchor}\n')
 (P/(name+'.txt')).write_text(text+' No cuts, no lens effects, no music, no dialogue.\n')
# The first van push-in washed the stripe over the rear door seam.
(P/'follow.args').write_text((P/'depart.args').read_text().split()[0]+' 817459 5 van\n')
(P/'follow.txt').write_text('The white delivery van drives steadily forward down the city street. Smooth parallel tracking shot from a vehicle following the van at exactly the same speed. The rear of the van stays the same size and in sharp focus while road markings and buildings pass. Both metal doors stay shut. Natural subdued colors, constant soft daylight, constant focal length, normal speed. A single stable shot, no zoom, no music, no speech.\n')
for name,anchor,seed,duration,text in [('curb','bank',121940,4,'The steel box on the left nudges the police car to the right. The black and white car rolls sideways ONCE onto its roof, all four wheels pointing up, and slides along the road upside down. Wide view. Camera rigidly mounted directly behind the police car. The overturned car is clearly visible at the end. Bright overcast light, high shutter speed, focus locked on the rear bumper at all times, clean lens, a single take without any cut.'),
 ('apron','skid',127341,4,'Fixed camera recording a vehicle crash test. On the left the sliding steel box strikes the side of the black and white police cruiser. The cruiser tips over to the right onto its side then its roof, skidding upside down on the pavement. All four tires face up as it grinds to a stop. Wide medium distance, sharp and clear. Full car always in view. No camera motion. Real time, continuous take.')]:
 pic=(P/(anchor+'.args')).read_text().split()[0]
 (P/(name+'.args')).write_text(f'{pic} {seed} {duration} {anchor}\n')
 (P/(name+'.txt')).write_text(text+' No music or speech.\n')
for name,anchor,seed,duration,text in [
 ('rollbar','bank',1374210,5,'In a wide view the metal block rams the rear left fender of the black and white sedan, forcing the sedan sideways. The police sedan tips onto its passenger side and rolls onto its roof, skids upside down and stops. The camera stays directly behind the sedan, the same two red tail lights are visible at all times. The block pulls away left. Clear forensic crash testing footage, flat overcast daylight. The elevated railway and the tall buildings remain in focus. Normal playback. Single continuous shot.'),
 ('undertow','bank',753165,4,'The metal cube clips the car hard. The police car immediately flips sideways onto its roof and slides upside down with four wheels in the air. Rear view, the entire stunt seen very clearly. The camera follows the car at a constant distance. Wide shot, crisp detail, sharp focus, one continuous take.')]:
 pic=(P/(anchor+'.args')).read_text().split()[0]
 (P/(name+'.args')).write_text(f'{pic} {seed} {duration} {anchor}\n')
 (P/(name+'.txt')).write_text(text+' No dialogue, no titles, no music.\n')

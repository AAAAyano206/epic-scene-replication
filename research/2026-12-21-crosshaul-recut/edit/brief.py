"""Create the shot cards from the measured cut list and the Crosshaul negative."""
from pathlib import Path
import csv,shutil
D=Path(__file__).resolve().parents[1]
X=D.parent/'2026-12-17-crosshaul'
V=D.parent/'2026-12-18-vault-study'
rows=list(csv.reader((V/'shots.csv').open(encoding='utf-8-sig')))
light=' Live-action 35mm action-unit photograph, real location on a wet downtown boulevard after a summer rain, pale overcast daylight, glass office towers on weathered concrete piers and a green elevated steel railway. Soft highlight rolloff, subtle grain, black wet asphalt, long muted reflections. No captions, no graphics, no illustration, no fantasy.'
box='a massive dark gunmetal cubic BANK VAULT, four metres high, broad recessed round combination door with a central steel handwheel on its rear face, flat skid base grinding on the asphalt, no wheels'
both='two speeding widebody four-door Ford F-150 Raptor pickup trucks, canary yellow truck in the left lane and cobalt blue truck in the right lane, black wheels, open beds, both tailgates visible, both facing AWAY'
police='black and white American police sedans with red and blue roof lights'
images={
'island':f'High view from a fourth-floor corner looking down the road. Near foreground, {box}. Two taut braided steel cables go forward from opposite upper corners of this vault toward the two rear tow hooks of {both}. Just ahead of the pickups is a narrow raised concrete median island with a single striped hazard post and flexible bollards, between the trucks. The trucks are poised to pass on opposite sides. Sharp geometry, wide street.',
'pole':f'A very low street-level telephoto stunt still. A short row of flexible yellow traffic bollards and a striped directional arrow sign on a narrow raised median in the immediate foreground. Behind it a few feet away {box} is skidding straight toward the sign, streaming white spray and orange sparks. Its steel wall fills the center of frame. A yellow pickup and a blue pickup are already disappearing on the two outer sides of frame. Two pursuit cars follow.',
'strike':f'Side-on stunt photograph, close to the street. On the LEFT, {box}, sliding sideways to the right, orange sparks under its leading corner. Its RIGHT edge is about to hit the driver side of a black and white police cruiser in the RIGHT half of the frame. The police car is broadside to us, facing the viewer slightly, red and blue lightbar flashing. Their two silhouettes are separate with a narrow strip of daylight between. A second police car brakes further back.',
'needle':f'Tension before impact. Asphalt-level camera in the middle of a wet avenue looking straight at TWO pickup trucks, cobalt blue on screen LEFT, canary yellow on screen RIGHT, both speeding directly toward us, grilles and headlights visible. They are in separate lanes, and through a narrow open gap between them one sees the tall front wall of a dark steel industrial safe dragged behind. Far behind that a distant column of {police}. The trucks are symmetrical, bold cinematic perspective.',
'bridge':f'Very high helicopter trailing wide shot of {both}, towing {box}. Two long taut thin steel cables form a V between the tailgates and vault. The trucks have just emerged from the shadow of an overpass onto a six lane suspension bridge across a wide river. The near edge of the overpass is visible below the camera, city harbour in the far distance, low cloud. Strong perspective, small convoy against a vast open cityscape.',
'shift':'Inside a moving yellow pickup truck, extreme macro shot from passenger side, one adult female driver in a khaki jacket grips the black automatic gear lever with her right hand, her other hand blurred on the left-side steering wheel. The left side of the dashboard is just in view. The chrome shift gate, a sliver of yellow door paint. Shallow focus. No face.',
'shower':f'Looking out from the shadow of an empty ground-floor storefront behind a plate glass window. Dark vertical window edge in the left foreground, parked cafe tables. Outside on the brightly backlit roadway a black and white police sedan is already skidding broadside directly toward the empty storefront, tilted on two wheels, flashing light bar, fractured windshield, small fragments scattering. Clear vehicle profile. No people.',
'trap':f'Elevated telephoto view down an avenue between green viaduct supports, looking at the front ends of a column of six {police}. A white box delivery truck is parked on the curb at right, deep shade beneath the bridge. Lots of empty space in the near foreground, long lens compression.'}
cards=[
('weight',2,'mass',5,'The camera hurtles after the same enormous steel vault in the center. The two pickups race away towing it. The vault shudders over a joint in the asphalt, spits a brief bright orange shower underneath and digs two parallel gouges in the wet roadway. Stay close behind the round steel door.'),
('split',160,'island',5,'Both pickup trucks accelerate away, separating just enough to go either side of the little traffic island. The yellow one passes left of the sign, blue right. Two long cables tauten across the island. The heavy vault slides forward in the middle lane, straight toward the sign. Hold the high view.'),
('cutpost',164,'pole',4,'The steel mass ploughs right over the median at speed. The sign bends away from the vault, its post snaps off at the foot, yellow bollards scatter and grit explodes out from the skid. Follow the sign down to the road with the camera.'),
('blast',170,'strike',5,'The enormous sliding steel vault hits the side of the cruiser HARD. The car is punched sideways to the right, its door buckles and its near wheels lift high. Glass and bright metal fragments burst out as the car rolls onto its side and keeps sliding away. Whip pan with the police car.'),
('roof',166,'flip',5,'The raised police sedan slams down onto its roof, the roofline caves in, glass granules scatter. It slides roof first on the wet pavement leaving a long glittering trail behind it. Stay at wheel height and follow to the end without cutting.'),
('pass',180,'needle',5,'Lock the camera between lanes. The two grilles grow VERY fast and flash past opposite edges of the camera. Immediately the vertical face of the massive steel safe fills the space between them. Camera cranes straight up above it to reveal the pursuing police convoy.'),
('horizon',251,'bridge',6,'Track forward high above the two racing pickups towing the massive steel safe on two tight lines. They never stop. The convoy races out over the water, one brief spray of sparks glints under the safe. Rise slowly until the bridge and water dwarf them.'),
('ambush',73,'merge',5,'The first two cruisers suddenly hook out of a side street onto the main road at speed. Rear ends slide out, tires grab. Whip pan after the first cruiser while the rest pour through the junction behind it.'),
('mirror',199,'rival',4,'In the mirror a flashing police cruiser closes aggressively and darts out to overtake. A second one fills the mirror behind it. Keep the mirror steady, roadside columns whip by.'),
('squeeze',73,'pinch',5,'A cruiser shoulders the blue pickup at high speed. Their adjacent front fenders rub, a brief spray of hot sparks, steering correction, the pickup breaks away. Keep both grilles in a fast low reverse tracking shot.'),
('decide',158,'pilot',4,'The driver glances sharply at her side mirror, eyes back on the road, pulls the steering wheel around and leans against her seat belt. The columns outside streak past. No speaking.'),
('yaw',43,'sweep',5,'The trucks break into a left turn together, back ends sliding. The following steel mass lags a beat then scythes wide right across the next lane throwing sparks. Pan with the swing, motion blurred buildings streak behind.'),
('barrels',65,'guard',4,'The speeding steel block plows straight through the line of plastic crash barrels. The barrels break free and tumble end over end across the slick asphalt as a fan of spray and chips falls toward the lens.'),
('rim',152,'low',4,'Follow the rear wheel at road height. Wheel spokes spin into a dense radial blur, tire compresses over a drain joint, one hard jolt of the suspension, fan of spray streams backward as the curb streaks by.'),
('strain',12,'reel',4,'The steel tow rope snaps taut and vibrates hard under enormous load, the shackle flexes slightly. The truck remains connected. Tarmac flies beneath the lens. Short natural vibration.'),
('rush',150,'pair',5,'Both trucks barrel toward the retreating camera, the blue to camera left, yellow to camera right. The trucks draw level, then begin to split to either side. Police lights close in between them.'),
('glass',172,'shower',4,'The cruiser punches through the shop window sideways at speed, rolls over the sill and crushes the empty tables. Glass bursts toward us and rains down. The camera jolts once on contact and holds.'),
('lock',135,'shift',3,'One short decisive gear change. Her hand moves the lever to the next detent then releases. Engine surges and camera trembles under acceleration.'),
('reinforce',181,'armada',5,'The front police sedan accelerates hard and blows past the lens to the left, revealing two more pairs of cruisers rushing towards the camera in close formation, tire spray and flashing lights.'),
('cover',213,'block',4,'The two cruisers collide nose to nose and spin apart, bonnets crumple and one headlight explodes. Metal and pieces bounce along the surface as a third cruiser skids to avoid them.'),
('cross',241,'barricade',5,'Under the railway, three patrol cars slide sideways across the avenue. The first car swerves across the centerline, blocking the cars charging behind. Track fast between the concrete columns.'),
('under',250,'curve',5,'Camera holds near the steel corner as both pickup trucks burst forward under the elevated railway, hauling the vault on two tight cables. The camera pans after them as they accelerate away out of the shadows.'),
('vanish',241,'mass',5,'Rise over the road as the yellow and blue pickup trucks pull ahead with the heavy bank vault grinding behind. Wet roofs whip beneath us, the trucks escape toward daylight under the high bridge.'),
('flash',201,'siren',4,'Track inches above the flashing lightbar at very high speed. Columns streak by, two cruisers ahead break formation to avoid scattered debris.'),
('hook',127,'pivot',5,'Both pickups countersteer and surge ahead together. The heavy vault swings out across the right of frame, leaving a curling scar in the asphalt and tearing up water. Pan after the vault.'),
('swarm',181,'trap',4,'The police pack races straight out of the darkness of the underpass toward camera, one pair darts right past the parked truck while a second pair cuts left. Pan to keep the leading cruiser in view.')]
suffix=' One continuous live-action stunt shot at full road speed. Natural shutter blur, real inertia, hard suspension, no slow motion, no cuts, no text, no music, no dialogue. Production sound only.'
def main():
 with (D/'edit/board.tsv').open('w')as file:
  out=csv.writer(file,delimiter='\t',lineterminator='\n')
  out.writerow(['take','source_shot','timecode','source_action','anchor','seconds'])
  for n,(take,i,anchor,secs,action) in enumerate(cards):
   still=anchor if anchor not in images else take
   if anchor in images:
    (D/'prompts'/f'{take}-image.txt').write_text(images[anchor]+light+'\n')
    ip=1249150+n
   else:
    shutil.copyfile(X/'stills'/f'{anchor}.png',D/'stills'/f'{anchor}.png')
    ip=(X/'prompts'/f'{anchor}.args').read_text().split()[0]
   (D/'prompts'/f'{take}.txt').write_text(action+suffix+'\n')
   (D/'prompts'/f'{take}.args').write_text(f'{ip} {4207200+n} {secs} {still}\n')
   out.writerow([take,i,rows[i][5],rows[i][10],still,secs])
if __name__=='__main__':main()

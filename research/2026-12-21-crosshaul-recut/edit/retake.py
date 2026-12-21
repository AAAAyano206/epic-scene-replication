from brief import D,light
def card(key,pic,vid,secs,desc,motion):
 p=D/'prompts'
 (p/(key+'-image.txt')).write_text(desc+light+'\n')
 (p/(key+'.txt')).write_text((p/(motion+'.txt')).read_text())
 (p/(key+'.args')).write_text(f'{pic} {vid} {secs} {key}\n')
card('median',933450,716423,5,'High rear chase view. A GIGANTIC four metre tall square dark steel bank strongroom absolutely fills the lower middle third of the view, large circular door almost touches all four edges and single central handwheel on the rear. The steel structure slides across the wet road with sparks. Ahead two much SMALLER yellow and cobalt blue pickup trucks speeding away on opposite sides of a slender center traffic island. Yellow truck on the left of the island, blue on its right. The raised island has a row of thin yellow bollards on it, directly in the path of the skidding strongroom. A taut steel tow cable goes from each end of the strongroom to the respective rear bumper. Wide view from high up.','split')
card('side',933451,716424,5,'Telephoto stunt still. Side of a black and white 2010 American police sedan fills the RIGHT half of the picture, its nose pointing to screen left, both doors clear in profile, red and blue police lights. On the left a HUGE four metre high dark gunmetal industrial bank safe with a broad round door and central wheel, sparks at the bottom, skids sideways broadside into the street toward the left front fender of the interceptor. A hairline gap remains. Low tracking camera.','blast')
card('span',933471,716427,6,'Looking DOWN at a river-crossing bridge from a helicopter following behind. At the VERY BOTTOM frame edge closest to camera a heavy industrial dark metal cubic vault with a large round mechanical door and wheel on back is skidding along, sparks underneath. Further ahead, at the TOP OF THE SHOT, two racing Ford Raptor pickups side by side, yellow left, blue right. Both rear bumpers visible, connected by twin long cables to the block trailing behind. Cable stayed bridge over open water, city on horizon. The order from bottom to top of the frame is big safe, long cables, tailgates, bridge towers, sea.','horizon')
card('swallow',933472,716428,5,'Two pickup trucks with bright headlights coming straight toward the camera, very close to the lens, one on either side of frame. Left grille is cobalt blue and right grille is canary yellow, both outer sides cropped by picture edges. In the gap between them stands the immense broad plain vertical bolted wall of a four-metre-high bank vault, twice the height of a truck, almost entirely obscuring the street behind. Very low frontal head on photograph.','pass')
# The first driver take never completed encoding. Use a new name, unchanged anchor and new seed.
p=D/'prompts'
(p/'look.txt').write_text((p/'decide.txt').read_text())
(p/'look.args').write_text((p/'decide.args').read_text().replace('4207210','716446'))
(p/'forked.txt').write_text((p/'split.txt').read_text())
(p/'forked.args').write_text('933450 716447 5 median\n')

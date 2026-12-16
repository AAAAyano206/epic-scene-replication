"""Director's reshoot coverage. The audience brief stays separate from the shot notes."""
from pathlib import Path
import json
here = Path(__file__).resolve().parent
people = {
 'red': 'a young adult East Asian woman with chin-length straight jet black bob, straight bangs, small silver hoop earrings, crimson leather jacket over an ivory shirt',
 'gray': 'a lean, silver-haired late fifties European man, brushed-back silver hair, stubble, black open collar shirt and black jacket',
 'yellow':'a Black woman in her early thirties with tight dark cornrows, small gold hoop earrings and a bright yellow racing jacket with black trim',
}
cars = {'red':'red Ferrari F40 with red bucket seats and a black dashboard', 'gray':'graphite McLaren 720S with black seats and a black dashboard','yellow':'bright yellow Lamborghini Aventador with black and yellow sports seats'}
where = {'red':'Speeding through a long underwater road tunnel. Alternating rows of warm amber overhead practical lamps, dark concrete, motion streaks in the glass. Low key amber light on her face, blue emergency lighting behind.',
'gray':'Driving fast across a cable stayed suspension bridge over the harbor at first pale apricot sunrise. Reflections of the cables, bright dawn sky and fleeting silver shadows on the glass. Cool dark cabin.',
'yellow':'Fast on a wet dock expressway lined with shipping containers in cool predawn blue, rows of distant sodium streetlights. Rain beads on the side glass.'}
action = {'red':'She hears a devastating confession. She blinks, breath catches, lips part slightly, swallows and grips the wheel, looks straight ahead, tearful eyes then resolve. Tunnel light passes rhythmically across her face and the dark empty seat.',
'gray':'He glances sharply to one side then the other with his eyes, jaw clenched, then looks straight ahead. The bridge cables cast travelling shadows across his brow. He keeps both hands on the steering wheel.',
'yellow':'She glances sideways briefly at the other car then returns her eyes to the road, speaks calmly to her team and tries a little smile. She keeps both hands on the wheel.'}
def design(vehicle, angle):
    person, car = people[vehicle], cars[vehicle]
    if angle=='flat':
        shot=f'Exterior, a hood mounted camera looking BACK through the entire front windscreen of a {car}. Close shot, little hood visible. In the RIGHT half of the picture {person} is buckled into the driver seat directly behind a round black steering wheel, hands gripping it. The LEFT half of the picture shows the vacant passenger bucket seat, its headrest very clear. A small rearview mirror and the console are BETWEEN the two seats. The driver is close beside the right edge of the windscreen.'
    elif angle=='across':
        shot=f'Interior, intimate three quarter view from a camera fixed high in the passenger corner of the dashboard of a {car}. On the far RIGHT of the frame {person} drives, shoulder close to the side window and dark door pillar. Hands on steering wheel visible low on the right, immediately below the driver. On the LEFT of the frame an unoccupied passenger bucket seat, separate headrest and inboard seat bolster in soft foreground. Dark roof lining, buckle, central divide, slanted upper door frame and side glass.'
    else:
        shot=f'Looking back at BOTH bucket seats through the windscreen of a {car}, lens on the passenger corner of the hood. LEFT side of picture, one empty front seat. RIGHT side of picture, {person} at the wheel, looking at the road. Dark diagonal shoulder belt. Side of the door next to the driver. The rearview mirror hangs well to the left of the driver, over a narrow central console. Wheel only on the RIGHT of the image.'
    start=f'Original live action 35mm motion picture still, candid tense crime drama. {shot} {where[vehicle]} Conventional left-hand drive, two seats side-by-side with a single occupant. Real skin texture, troubled expression, moody natural exposure with shadow detail, gentle glass reflections, no writing, no captions, no watermark, no collage.'
    motion=f'{action[vehicle]} Continuous live action at normal speed. Camera is rigidly mounted to the car with tiny road vibration, holds the original asymmetric framing. The driver stays on the RIGHT of the image, sitting close to the side window, the empty passenger bucket seat remains visible on the LEFT, console between them. The wheel stays aligned directly with the driver. Authentic reflections, passing exterior, no zoom, no cuts, no subtitles, no score.'
    if vehicle=='yellow' and angle=='across':
        motion=('A worried driver listens on her earpiece. One quick glance toward the side mirror, eyes wide. '
                'She takes a sharp breath, mouths two quick words, looks back ahead then exhales in relief. '
                'Her hands remain at the wheel. The yellow car interior stays solid and the empty black and yellow '
                'passenger seat stays in the left foreground. Moving container cranes streak by in the window. '
                'Single continuous real time car rig shot. No cuts, no titles or music.')
    return start, motion
schedule=[('red','flat'),('gray','flat'),('red','across'),('gray','across'),('yellow','flat'),('red','corner'),('gray','corner'),('yellow','across')]
if __name__=='__main__':
    manifest={}
    for i,(car,angle) in enumerate(schedule):
        n=car+'-'+angle
        image,motion=design(car,angle)
        (here/'prompts'/f'{n}-image.txt').write_text(image+'\n')
        (here/'prompts'/f'{n}.txt').write_text(motion+'\n')
        manifest[n]=dict(car=car,view=angle,steering='left',image_seed=761501+i,video_seed=881501+i)
    (here/'camera.json').write_text(json.dumps(manifest,indent=2)+'\n')
    (here/'prompts'/'still.list').write_text(''.join(f"{n} {rec['image_seed']}\n" for n,rec in manifest.items()))

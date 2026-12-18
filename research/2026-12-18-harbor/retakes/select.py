"""Retake the seating and guarded-release shot from the back bench."""
from pathlib import Path
D=Path(__file__).resolve().parent
for i in range(8):
    blue=i<6
    who=('A dark skinned 38-year-old man with close-cropped black hair and short beard, charcoal rain shell, tight black driving gloves, one gray fabric wristband on his right hand' if blue else 'A thirty-five-year-old South Asian woman with dark hair in a tight low ponytail, ochre work jacket, no gloves')
    angle=['Wide interior shot photographed from between the two rear headrests, BOTH front seats seen from behind, lens facing straight ahead toward the windshield.', 'Close photograph made INSIDE the car, looking FORWARD over the right shoulder of the driver. The far left edge of frame is his ear. Focus on gloved hands, steering column and the transmission tunnel.', 'Camera on the dashboard facing back at the two bucket seats, driver on the RIGHT of the IMAGE and vacant seat on the LEFT of the image.', 'Straight on view from the rear bench looking through windshield, left shoulder of driver in foreground on the left, dashboard and road visible ahead.', 'Behind the driver looking steeply DOWN at their lap. Interior shot, 35mm. Framed tightly on one leather steering wheel, the center console, seatbelt buckle and one hand.', 'From the back seat looking directly forward, camera 15cm above the hand brake aimed at the dashboard. The driver and wheel fill only the left third of the frame, right side empty.'][i%6]
    prop='A small palm-sized orange hinged switch guard, one ivory diagonal scar. It is fixed flat in the black plastic center console BETWEEN the seats beside the gear lever. It remains closed. Both hands on steering wheel.' if blue else 'Two hands on the steering wheel. Coiled radio handset on the dash.'
    text=angle+' '+who+' driving a '+('cobalt blue' if blue else 'canary yellow')+' American left hand drive pickup. Black 3-point seatbelt. '+prop+' Through the windscreen an old port city with wet asphalt moving at high speed. The cabin is dark. Soft grey daylight, moving water streaks, realistic live action 35mm film, natural color and grain. Only one steering wheel. No text.'
    n=f'r{i+1:03}'
    (D/(n+'-image.txt')).write_text(text+'\n')
    (D/(n+'.args')).write_text(f'{164903+i} {110355+i} 5 {n}\n')

"""Frozen per-view cues for the black two-seat hardtop. No input photographs."""
import json
from pathlib import Path

here = Path(__file__).resolve().parent.parent
original = here.parent / '2026-12-24-p1'
views = [
    'Straight-on front elevation, centered and symmetrical, looking into the windshield, the nose fills half the frame width. Narrow angular LED headlamps.',
    'Front three-quarter view, the nose of the car at image LEFT closest to the lens, receding towards the RIGHT. Narrow angular LED headlamps.',
    'Exact full left side profile, nose pointing LEFT, camera perpendicular to both wheels.',
    'Low rear three-quarter view. Rear nearest the camera on image RIGHT, nose receding to image LEFT. Slim red Y-shaped taillights, twin high-mounted circular exhaust pipes, engine louvers, black diffuser.',
    'Straight-on REAR view, centered and symmetrical. Red Y-shaped taillights, twin high-mounted circular exhaust pipes and engine louvers above the rear window, black diffuser.',
    'Exact full right side profile, nose pointing RIGHT, camera perpendicular to both wheels. Round fuel door on the rear quarter panel.',
]
subject = ('A single stationary black 2019 Lamborghini Huracán EVO two-door hardtop coupe, factory Nero Noctis gloss black. '
           'Closed clear smoked windows, two black bucket seats, compact gloss black mirrors. '
           'Satin graphite wheels with five split Y spokes, diamond cut edges, gold center caps, cross drilled discs and small red brake calipers. '
           'Black low-profile rubber tires. Tiny horizontal RED reflector immediately behind the rear wheel on the outer bumper; orange front side marker.')
place = ('Real automotive editorial photograph, completely unoccupied concrete stadium forecourt, low camera, full car, 50 mm lens. '
         'Cool cloudy daylight through one continuous luminous white cloud layer, broad soft white highlights over the black paint, '
         'detailed shadow tones, soft tire contact shadows. Slightly weathered concrete. Restrained color film response.')
def prompt(i, variant):
    if variant=='legacy':
        return json.loads((original/'k3'/('%02d.json'%i)).read_text())['prompt']
    env=place
    if variant=='yard':
        env=('A real on-location car photograph from a low tripod in an urban motor pool yard. '
             'Long low concrete garages on all four sides, pale weathered concrete support pillars, '
             'recessed dark gray industrial roller shutter doors in each bay, continuous overhanging eaves. '
             'Dull worn asphalt. Overcast open sky providing diffuse reflected light on black clearcoat, '
             'detailed black levels, subtle grime on tire shoulders. Natural unretouched daylight photograph, 50 mm lens.')
    return ' '.join([views[i-1],subject,env])
if __name__=='__main__':
    (here/'prompts.json').write_text(json.dumps({k:[prompt(i,k) for i in range(1,7)] for k in ['legacy','fixed','yard']},ensure_ascii=False,indent=2)+'\n')

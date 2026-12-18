"""Original H3 photography for rigid facade projection, 3D reflection cards and casting."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'prompts'
plates={
'atrium':'An entire 27 metre wide by 15 metre tall facade, three full storeys of a port city department store. Floor to ceiling dark steel framed window wall. Strong vertical brass mullions, ochre stone piers. Direct view into a deep, warmly illuminated retail lobby through mildly reflective glass. High-end clothing on racks, illuminated mannequins and several suspended copper pendant lamps. Upper two floors are office windows with venetian blinds partly drawn. Pale grey overcast day.',
'market':'An entire 27 by 15 metre three story facade on a historic metropolitan waterfront. Weathered pale terracotta brick, dark green casement windows, projecting steel lintels, stone window sills, patina and service pipes. Ground floor is a fully glazed bustling fish market interior with deep green iron columns, warm lamps, vegetable crates, cafe stools. Daylight.',
'tower':'A flat curtain wall of a contemporary glass skyscraper, 32 metres wide and 18 metres tall. The frame is filled with five complete rows of floor to ceiling office windows, dark bronze metal vertical and horizontal mullions, unevenly open venetian blinds, different interiors with warm glowing linear fluorescent fixtures, muted desaturated reflection of nearby office blocks and pale sky, lived-in, subtle staining at seams.',
'bank':'An entire 27 by 15 metre limestone and steel bank facade at street level. Three tall stories of narrow high windows with dark metal framing between pale fluted limestone piers, recessed bank doors of mirrored bronze, golden lit lobby with large potted plants. Lived-in, urban, wealthy but weathered, neutral daylight.',
'foundry':'The entire 27 by 15 metre wall of a dockside warehouse. Old red brick, patinated faded petrol blue steel factory doors, industrial rolled steel frames, irregular loading shutters, filmic grime, electrical conduits, rust streaks. Cool overcast day.',
'rooms':'A full frame architectural photograph of five floors of shabby waterfront apartment windows and balconies, walls with turquoise peeling stucco, white laundry and air conditioner units. Urban realism, 1970s port buildings.'
}
for i,(name,desc) in enumerate(plates.items()):
 t=desc+' Straight-on elevation photograph of one flat building facade, perfectly front parallel with no perspective distortion. Exact horizontal and vertical lines. Cropped edge to edge, frame filled by the wall from street threshold to upper windows. NO sky, NO pavement, no visible side walls, no cars or people, no legible signage, no text. Architectural survey, highly detailed realistic texture, photographic exposure.'
 (root/(name+'-image.txt')).write_text(t+'\n')
 (root/(name+'.args')).write_text(f'{931065+i} {38461+i} 5 {name}\n')

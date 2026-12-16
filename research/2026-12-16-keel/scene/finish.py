"""Bind sampled albedo/occlusion to the rendered materials, and scrape the wet deck along the real path."""
from pathlib import Path
import json,numpy as np,cv2 as cv
def albedo(source,data):
    path=source/'texture-manifest.json'
    light=np.ones_like(data['normal'])
    if path.exists():
        binding=json.loads(path.read_text())['bindings']
        ids=data['source_material_id']
        for link in binding:
            if 'Base Color' not in link['targets'] and link['image']!='body_ao':continue
            pick=np.flatnonzero(ids==link['source_material_id'])
            if not len(pick):continue
            pix=cv.imread(str(source/link['file']))
            h,w=pix.shape[:2]
            u,v=data['uv0'][pick].T
            col=pix[np.int32((1.-v)*h)%h,np.int32(u*w)%w,::-1].astype('f')/255.
            light[pick]=.54+.46*col
    return light

def tracks(m):
    # One texel is 22.5 mm across the deck, 46.9 mm in the travelling direction.
    # Pixel values are earliest sample times. The same lookup also applies in a reverse-angle shot.
    marks=np.full((4096,1024),65535,'uint16')
    def pixel(x):return round((x[0]+10.)*1024./23.),round((x[1]-173.)*4096./192.)
    for i in range(len(m['pos'])-1,790,-1):
        kind=m['contact_kind'][i,0]
        if np.linalg.norm(m['lin_vel'][i,0])<.69:continue
        if kind==5:
            x=m['contact_point'][i,0]
            if x[2]<.09:
                cv.ellipse(marks,pixel(x),(4,6),.0,.0,360.,i,-1)
        if i>1168:continue
        for j in range(4):
            x=m['wheel_centres'][i,0,j];last=m['wheel_centres'][i-1,0,j]
            if x[2]>.384 or x[1]<187.:continue
            if abs(m['lin_vel'][i,0] @ m['rot'][i,0,:,0])<.7:continue
            cv.line(marks,pixel(last),pixel(x),i,6)
    return marks.astype('f')/120.

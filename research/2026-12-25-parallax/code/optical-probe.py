"""Cycles render region. Same lens and camera, 3x sample density, no digital enlargement."""
from pathlib import Path
path=Path(__file__).with_name('rig6.py')
src=path.read_text()
probe="""    corners={5:(716,561,616,312),1:(713,460,616,312),3:(391,612,395,380),6:(1230,612,395,380)}
    x0,y0,dx,dy=corners[i]
    assert (a.w,a.h)==(6144,3456)
    rd=sc.render;rd.use_border=True;rd.use_crop_to_border=True
    rd.border_min_x=x0/2048;rd.border_max_x=(x0+dx)/2048
    rd.border_min_y=1-(y0+dy)/1152;rd.border_max_y=1-y0/1152
"""
here=path.parent
src=src.replace("exec(compile(base,str(up),'exec'))","")
exec(compile(src,str(path),'exec'))
base=base.replace('    sc.frame_set(i);',probe+'    sc.frame_set(i);').replace('width=a.w,height=a.h,','width=dx*3,height=dy*3,gate=[a.w,a.h],roi_at_2048=[x0,y0,dx,dy],')
# Pixel borders can be truncated by one at fractional coordinates.
base=base.replace("    (dest/f'{i:02}.json').write_text", """    import struct
    with (dest/f'{i:02}.png').open('rb') as fp:
        fp.seek(16)
        w_png,h_png=struct.unpack('>II',fp.read(8))
        if (w_png,h_png)!=(meta['width'],meta['height']):
            meta['requested_window']=[meta['width'],meta['height']]
            meta['width'],meta['height']=w_png,h_png
    (dest/f'{i:02}.json').write_text""")
exec(compile(base,str(up),'exec'))

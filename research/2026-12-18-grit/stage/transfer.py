"""Sample a working negative at 24 Hz for video-to-video tests. Never interpolate frames."""
from edition import c,G
import sys,json
for name,a in [('strike',6630),('front',6120)]:
    c.encode(G/'scans'/f'{name}.mp4',(c.read(i) for i in range(a,a+600,5)),24,13)

"""Tow points for the lateral tracking shot. All coordinates are in the unflipped camera."""
import cv2 as cv
import numpy as np

# Knots every seven frames. Each row contains the three spurious strands
# (image-left, mid, hub), the far hitch and the near hitch.
K = np.array([
 [465,457,215,446, 496,494,490, 525,502,484, 351,476, 212,503,490,518],
 [468,458,222,448, 502,499,497, 530,510,495, 375,477, 235,504,533,518],
 [473,462,240,448, 503,501,498, 547,518,496, 417,472, 255,507,599,513],
 [475,468,244,448, 512,506,501, 575,540,511, 466,473, 279,509,684,516],
 [483,463,244,446, 532,511,500, 571,536,510, 502,474, 292,511,748,514],
 [480,463,252,446, 549,524,500, 585,547,515, 533,470, 309,505,808,501],
 [479,465,260,447, 558,530,504, 590,550,516, 576,468, 350,510,855,500],
],float)

def side_pass(frame,ix):
    if not 0<=ix<=42:
        raise ValueError('bend is calibrated for frames 0..42')
    k=ix/7
    a=int(k)
    v=K[a]*(1-k+a)+K[min(a+1,6)]*(k-a)
    tile=frame[398:748].copy()
    mask=np.zeros(tile.shape[:2],np.uint8)
    def strip(pts,width):
        pp=np.rint(np.array(pts)-[0,398]).astype('int32')
        cv.polylines(mask,[pp],False,255,width,cv.LINE_AA)
    x,y=v[10:12]
    strip([(0,v[0]),(100,v[1]),(v[2],v[3])],9)
    for h in (4,7):
        strip([(0,v[h]),(x*.38,v[h+1]),(x*.62,v[h+2]),(x*.82,y+10),(x,y)],14)
    for h in [4,7]:
        middle=[496,500,500,513,523,536,547] if h==4 else [510,518,530,553,552,565,571]
        strip([(0,v[h]),(100,np.interp(k,np.arange(7),middle)),(x*.42,v[h+1]),(x*.62,v[h+2]),(x*.82,y+12),(x,y)],18)
    tile=cv.inpaint(tile,mask,4,cv.INPAINT_NS)
    t=cv.GaussianBlur(tile,(13,13),3.5)
    tile[mask>0]=t[mask>0]
    for j,(p,q) in enumerate([v[12:14],v[14:16]]):
        q-= (7 if j==0 else 3)
        end=587+ix*1.7 if j==0 else 660+ix*1.2
        t=np.linspace(0.,1.,65)
        xy=np.column_stack([p*(1-t),q-398+(end-q)*t+9*t*(1-t)])
        over=tile.copy()
        for dy,c,width in [(1.0,(32,32,31),3+j),(-.25,(124,130,132),2+j),(-1.0,(209,211,210),1)]:
            pts=np.rint((xy+[0,dy])*16).astype(np.int32)
            cv.polylines(over,[pts],False,c,width,cv.LINE_AA,shift=4)
        opacity=(.49 if j==0 else .65)-ix*.005
        tile=cv.addWeighted(over,opacity,tile,1-opacity,0)
    out=frame.copy()
    out[398:748]=tile
    return cv.flip(out,1)

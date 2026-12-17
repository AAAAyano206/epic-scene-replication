"""Track the two hitches as the camera drops behind the convoy in the underpass."""
import cv2 as cv
import numpy as np

POINTS = np.array([
    [50,-71,618,1420,618], [54,154,551,1216,553], [58,254,547,1110,549],
    [62,323,536,1053,535], [66,368,526,1011,528], [70,417,518,986,520],
    [76,456,506,960,511], [82,499,492,935,494], [90,530,482,903,483],
    [102,552,473,844,474], [114,575,461,805,465]
],float)

def underpass(frame,ix):
    front=frame.copy()
    if ix>=50:
        xy=[np.interp(ix,POINTS[:,0],p) for p in POINTS.T[1:]]
        for side,(x,y) in enumerate([xy[:2],xy[2:]]):
            target=-480 if side==0 else 1824
            over=front.copy()
            u=np.linspace(0.,1.,45)
            pts=np.column_stack([x+(target-x)*u,y+(768-y)*u+18*u*(1-u)])
            width=np.interp(ix,[50,62,78,114],[6.0,4,3,2])
            for j in range(len(pts)-1):
                q=int(round(width+5*u[j]))
                for delta,c,d in [(0,(16,16,17),q),(-1,(89,87,84),q-2),(-2,(143,145,148),1)]:
                    a,b=np.rint(16*(pts[j:j+2]+[0,delta])).astype('int32')
                    cv.line(over,a,b,c,max(1,d),cv.LINE_AA,shift=4)
            front=cv.addWeighted(over,.72,front,.28,0)
    # One continuous digital pull back as both trucks go under the covered road.
    t=np.clip((ix-46)/30,0,1)
    pad=int(round(124*(1-t*t*(3-2*t))))
    if pad:
        front=cv.resize(front[0:768-round(2*pad*768/1344),pad:1344-pad],(1344,768),interpolation=cv.INTER_LANCZOS4)
    return front

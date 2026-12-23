"""One car-local photograph of the door, with per-frame perspective and relighting."""
import cv2 as cv,numpy as np
# Corners are the two ends of the outer sill and window belt respectively,
# projected in the 1344x624 camera. Kept separate from the evaluation tube.
corners=np.array([
[[656,223],[774,195],[826,239],[712,281]],
[[663,220],[778,190],[831,243],[720,289]],
[[673,218],[787,188],[839,251],[729,300]],
[[682,215],[797,187],[845,260],[736,306]],
[[693,218],[807,192],[851,272],[743,320]],
[[706,226],[818,200],[855,287],[748,336]],
[[718,236],[826,209],[859,303],[754,353]],
[[730,249],[835,221],[861,321],[759,373]],
[[740,268],[843,241],[862,344],[760,397]],
[[747,288],[848,258],[861,367],[759,425]],
[[752,295],[850,262],[858,374],[758,436]],
[[754,301],[850,266],[851,382],[751,446]],
[[753,302],[847,276],[841,392],[742,447]]],dtype='f')
# The five recorded attachment points provide an independent scale and yaw
# prior for the perspective fit, preventing accumulated vertical stretch.
import door
def regularize(physical,ratio):
    line=door._lines()
    stable=np.array([cv.perspectiveTransform(physical[:1],door._similarity(line[31],line[i]))[0] for i in range(31,44)])
    return physical*(1-ratio)+stable*ratio
corners=regularize(corners,.77)
def prep(frames,amount=.92,halo=0):
    a=frames[31].astype('f')
    results={}
    for i in range(32,44):
        base=frames[i].astype('f');poly=corners[i-31]
        m=cv.getPerspectiveTransform(corners[0],poly)
        donor=cv.warpPerspective(a,m,(1344,624),flags=cv.INTER_CUBIC)
        mask=np.zeros(base.shape[:2],'f')
        cv.fillConvexPoly(mask,poly.astype('i4'),1.)
        if halo:mask=cv.dilate(mask,np.ones((halo*2+1,halo*2+1),'u1'))
        mask=cv.GaussianBlur(mask,(0,0),3.5)
        # Rigid surface under moving window and tyre. Pool only low-frequency
        # irradiance over the white paint. Keep reflected light from this frame.
        shade=cv.GaussianBlur(base-donor,(0,0),13.)
        colour=np.clip(shade,-37,37)
        mix=donor+.8*colour
        weight=amount*min(1,(i-31)*.36,np.clip((44-i)/5,0,1))
        Y=cv.cvtColor(base,cv.COLOR_BGR2GRAY)
        Z=cv.cvtColor(donor,cv.COLOR_BGR2GRAY)
        reject=cv.GaussianBlur(((Y<39)&(Z>108)).astype('f'),(0,0),3)
        mask*=weight*(1-reject)
        results[i]=np.clip(base+(mix-base)*mask[:,:,None],0,255).astype('u1')
    return results

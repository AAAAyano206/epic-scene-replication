"""Two depth planes. Rebuild the part of the far plane hidden by the spinning tyres,
then project that plane toward the escape lane behind the uninterrupted near car."""
import numpy as np,cv2 as cv
cv.setNumThreads(1)
def ease(a):
    a=np.clip(a,0.,1.);return a*a*(3-2*a)
# Frame, vault rect, near tyre top centre, far tyre top centre,
# near upper deck, inner exhaust, far upper deck. Full decoded pixels.
guide=np.array([
[34,425,113,756,358,596,188,820,164,218,555,224,210],
[38,472,99,780,321,646,184,830,177,268,564,253,233],
[42,505,94,797,295,685,201,854,210,287,560,268,265],
[46,533,91,815,276,697,202,856,219,280,564,249,260],
[50,570,96,843,269,712,200,877,210,276,584,243,255],
[54,608,99,871,265,726,194,897,206,267,596,232,248],
[58,655,103,898,258,749,198,918,202,265,631,230,245],
[62,698,108,926,254,771,199,935,202,260,650,232,243],
[66,739,114,953,252,797,201,963,207,263,683,235,245],
[70,784,119,979,249,816,205,980,206,269,700,235,246],
[76,834,126,1015,247,842,210,995,206,270,732,232,249],
[82,882,132,1048,245,863,226,1015,209,270,757,228,246],
[89,932,138,1080,245,888,234,1038,215,270,779,222,245],
[95,966,140,1109,245,912,230,1068,216,277,792,220,244]],float)
def controls(i):return [np.interp(i,guide[:,0],col) for col in guide[:,1:].T]
X,Y=np.meshgrid(np.arange(1344,dtype='f'),np.arange(360,dtype='f'))
def get_face():
    from pathlib import Path
    movie=Path(__file__).resolve().parents[2]/'2026-12-23-coast/outputs/glide.mp4'
    v=cv.VideoCapture(str(movie));img=v.read()[1];v.release()
    def plane(px,w):
        mat=cv.getPerspectiveTransform(np.float32(px),np.float32([[0,0],[w-1,0],[w-1,199],[0,199]]))
        return cv.warpPerspective(img,mat,(w,200))
    f=np.hstack([plane([[195,213],[371,249],[388,471],[213,415]],205),
                 plane([[376,249],[554,192],[558,380],[393,466]],93)])
    return cv.GaussianBlur(f,(5,5),1.1).astype('f')*np.float32([.98,.86,.71])+np.float32([14,13,14])
face=get_face()
def apply(i,frame,strength=1.0):
    if i<35 or strength<=0:return frame.copy()
    l,t,r,b,wx,wy,fx,fy,deck,pipe,pipey,mid=controls(i)
    phase=ease((i-34)/37)*strength
    frac=1.-.395*phase
    # Farther convoy, same perspective. Keep the left facade and the
    # foreground pavement fixed by continuously feathering the remap.
    # Continuous disparity on the facade, without a double-exposure dissolve.
    # Piecewise monotone projective image map. The left building fills
    # exposed space, bridge towers at the right remain single, rigid contours.
    dest=1370+(l-1370)*frac
    mx=np.where(X<dest,X*l/dest,1370+(X-1370)/frac)

    mx=X+(mx-X)*ease((X-315)/max(dest-318,100))
    blend=ease((X-dest+255)/246)
    my=np.where(Y<169+(t-169)*frac,Y*t/(169+(t-169)*frac),169+(Y-169)/frac)
    my=Y+blend*(my-Y)
    sx=np.maximum(0,mx).astype('f');sy=my.astype('f')
    # Reconstruct the narrow band previously behind the car before reducing.
    # A clipped roof edge and two elliptical tyre crowns delimit visibility.
    u=np.arange(1344,dtype='f')
    edge=np.interp(u,[0,l-210,l-68,pipe-11,pipe+39,wx-38,wx+30,fx+28,fx+58,1343],
                   [194,194,min(208,deck),pipey-7,pipey-5,mid-7,mid-8,mid-9,298,312]).astype('f')
    for cx,cy,w,h in [(wx,wy,51,82),(fx,fy,35,65)]:
        arc=cy+h*(1.-np.sqrt(np.maximum(0,1.-((u-cx)/w)**2)))
        edge=np.where(abs(u-cx)<w,np.minimum(edge,arc),edge)
    edge=np.minimum(edge,np.interp(u,[0,l-305,l-42,l+4,wx+25,fx+45,fx+53,1343],[195,195,202,219,247,246,313,315]))
    edge=np.maximum(edge,np.interp(u,[0,fx+42,fx+56,1343],[0,0,315,315]))
    hold=np.broadcast_to(edge,(360,1344)).astype('f')
    # Complete the vault bottom using clean sheet metal at the edge of
    # this same face. Do not duplicate a wheel or part of its lock.
    a=frame[:360]
    # Reproject a complete rear face from the first frame. No tyre-shaped
    # blank strip should remain when the far vehicle becomes smaller.
    floor=b-6*(X-l)/(r-l)
    metal=cv.remap(face,((X-l)*297/(r-l)).astype('f'),((Y-t)*199/(b-t)).astype('f'),cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    road=cv.remap(a,(1192+(X-l)*.21).astype('f'),np.clip(255+(Y-b)*.79,253,350).astype('f'),cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT)
    road=cv.GaussianBlur(road,(15,5),2.8).astype('f')
    plate=(ease((X-l+2)/4)*ease((r-X+2)/4)*ease((floor-Y+2)/4))[:,:,None]
    extra=metal*plate+road*(1-plate)*(.51+.38*ease((Y-floor)/39))[:,:,None]
    behind=ease((Y-hold+17)/22)*ease((X-l+79)/70)*ease((fx+76-X)/29)
    behind=np.maximum(behind,ease((Y-t-39)/50)*plate[:,:,0]*.91)
    behind=np.maximum(behind,ease((Y-244)/12)*ease((X-l+155)/62)*ease((fx+180-X)/85))
    # Keep a continuous roadway underneath the occluded pickup.
    behind=np.maximum(behind,ease((Y-208)/16)*ease((X-r+2)/12)*ease((fx+94-X)/23))
    extra+=((1-plate)*ease((X-r)/14)[:,:,None]*ease((Y-184)/36)[:,:,None])*(road*.86-extra)
    # Preserve the visible yellow cab, with a soft shadow beneath it.
    cab=ease((X-r+4)/6)*ease((fx+46-X)/34)*ease((224-Y)/19)
    behind*=1-cab
    # Smooth the recovery around the occluded pickup. The existing steel
    # line to the blue pickup continues out from the far edge.
    behind=cv.GaussianBlur(behind,(15,13),3.1)
    far=a.astype('f')+(extra-a)*behind[:,:,None]
    # Match the projected steel cable to the blue truck's lower tow point.
    tx=np.interp(i,[34,42,50,58,66,76,89,95],[907,936,960,1000,1039,1089,1135,1149])
    ty=np.interp(i,[34,42,50,58,66,76,89,95],[292,248,249,238,235,235,234,230])
    if i>=40:
        lead=b-9
        ab=ease((X-r)/2)*ease((tx-X)/2)
        axis=lead+(ty-lead)*(X-r)/max(1,tx-r)
        line=ab*ease((i-40)/13)*np.exp(-((Y-axis)/1.42)**2)
        far*=1-.55*line[:,:,None]
    target=cv.remap(far,sx,sy,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    # Uncovered roadway below projected vault is shaded by its lower edge.
    road2=cv.remap(a,(1190+(X-l)*.222).astype('f'),(256+np.maximum(0,Y-241)*.89).astype('f'),cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT)
    road2=cv.GaussianBlur(road2,(15,7),3.1).astype('f')*.72
    clear=ease((sy-np.maximum(b+1,266))/25)*ease((X-l+130)/121)*ease((1315-X)/85)
    target+=clear[:,:,None]*(road2-target)
    alpha=ease((hold-Y+4)/9)*ease((318-Y)/64)
    alpha*=ease((i-34)/9)
    # The far image is progressively pinned to the guardrail on the left.
    # The top keeps one copy of each column and suspension cable.
    alpha*=1.-ease((Y-151)/60)*ease((l+4-X)/130)
    alpha*=1.-ease((Y-180)/32)*ease((l-22-X)/44)
    res=frame.copy()
    res[:360]=np.clip(a+(target-a)*alpha[:,:,None],0,255).astype('u1')
    return res

"""Reset the two short rope heads while the final camera cranes up."""
import cv2 as cv
import numpy as np

# x/y coordinates in the full-resolution image. Old start, vault edge, bumper hitch.
L=np.array([[264,280,489,395,103,308],[298,287,517,404,154,313],
 [336,300,551,404,205,329],[369,319,573,412,258,339],
 [402,339,595,420,303,356],[446,349,610,425,357,370],
 [475,369,617,431,391,385],[502,382,626,444,439,400]],float)
R=np.array([[1043,275,874,372,1193,305],[1024,283,847,381,1156,311],
 [994,299,819,394,1117,322],[966,318,800,398,1068,334],
 [942,334,782,404,1024,344],[907,346,770,412,983,356],
 [884,366,757,425,951,374],[859,383,744,438,922,390]],float)

def ascent(frame,i):
    if i<16 or i>=46:return frame
    out=frame.copy()
    frac=min(7,(i-16)/4)
    ix=min(6,int(frac))
    for knots in (L,R):
        a,b,c,d,x,y=(ix+1-frac)*knots[ix]+(frac-ix)*knots[ix+1]
        src=out[210:480].copy()
        mask=np.zeros(src.shape[:2],np.uint8)
        cv.line(mask,(round(a),round(b)-210),(round(c),round(d)-210),255,16,cv.LINE_AA)
        fixed=cv.inpaint(src,mask,4,cv.INPAINT_NS)
        over=fixed.copy()
        cv.line(over,(round(x),round(y)-210),(round(c),round(d)-210),(53,55,54),3,cv.LINE_AA)
        cv.line(over,(round(x),round(y)-211),(round(c),round(d)-211),(153,151,147),1,cv.LINE_AA)
        fused=cv.addWeighted(over,.62,fixed,.38,0)
        opacity=min(1.,(46-i)/5)
        out[210:480]=cv.addWeighted(fused,opacity,src,1-opacity,0)
    return out

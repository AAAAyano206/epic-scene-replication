"""Finish the lane split. The camera runs between the tow lines then passes the cruiser."""
import cv2 as cv
import numpy as np
# frame, left and right hitch, small false strands at the hubs (wheel x,y then loose end x,y).
TRACK=np.array([
[14,-170,611,1403,606,319,578,118,675,998,556,1220,665],
[16,-114,601,1340,601,329,572,121,673,991,554,1215,656],
[20,-60,587,1296,587,360,557,146,662,964,541,1135,610],
[24,60,559,1229,557,397,536,244,607,944,524,1060,561],
[28,145,537,1166,535,423,521,309,566,930,508,1043,545],
[32,210,518,1112,516,444,503,346,540,919,500,1011,524],
[36,260,510,1077,511,448,495,389,515,915,490,971,511],
[40,297,497,1058,494,456,479,418,487,919,478,950,486],
[45,333,487,1043,483,456,479,418,487,919,478,950,486],
[50,364,472,1025,472,0,0,0,0,0,0,0,0],
[55,390,463,995,462,0,0,0,0,0,0,0,0],
[60,422,453,975,455,0,0,0,0,0,0,0,0],
[66,449,444,951,450,0,0,0,0,0,0,0,0],
[73,478,441,932,443,0,0,0,0,0,0,0,0],
[82,507,432,906,434,0,0,0,0,0,0,0,0],
],float)
def threaded(frame,ix):
    if ix>82:return frame
    vals=np.array([np.interp(ix,TRACK[:,0],z) for z in TRACK.T[1:]])
    out=frame.copy()
    if 14<=ix<41:
        mask=np.zeros(frame.shape[:2],np.uint8)
        for a,b,x,y in vals[4:].reshape(2,4):
            cv.line(mask,(round(a),round(b)),(round(x),round(y)),255,18,cv.LINE_AA)
        out=cv.inpaint(out,mask,4,cv.INPAINT_NS)
    if ix>=17:
        layer=out.copy()
        for s,(a,b) in enumerate(vals[:4].reshape(2,2)):
            # Hawsers leave the frame at opposite sides. Keep off the oncoming cruiser.
            x=-70 if s==0 else 1414
            y=b+np.interp(ix,[17,34,51,70,82],[40,105,119,78,30])
            if s==0 and ix>=65:
                continue
            if s==1 and ix>=76:
                continue
            for offset,col,width in [(0,(36,36,34),4),(-1,(181,184,188),2)]:
                p,q=np.rint(np.array([[a,b+offset],[x,y+offset]])*16).astype('int32')
                cv.line(layer,p,q,col,width,cv.LINE_AA,shift=4)
        alpha=np.interp(ix,[17,30,44,56,65,76],[.55,.77,.71,.59,.40,0])
        out=cv.addWeighted(layer,alpha,out,1-alpha,0)
    # Do not show the axle illusion at the start of the source.
    t=np.clip((ix-18)/29,0,1)
    pad=round(143*(1-t*t*(3-2*t)))
    if pad:
        out=cv.resize(out[:768-round(2*pad*768/1344),pad:1344-pad],(1344,768),interpolation=cv.INTER_CUBIC)
    return out

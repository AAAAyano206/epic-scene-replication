"""Reconcile low contrast drift between H3 estimates of the SAME physical sample."""
from picture import *
def correct(left,right,i):
 # Keep the selected exposure alone where there is any large edge disagreement.
 # Only compatible colours may be consolidated. Never read t-1 or t+1.
 t=i/24.;w=t*t*(3-2*t)
 if not i or i==24:return left,right
 delta=cv.absdiff(left,right)
 mx=cv.max(delta[:,:,0],cv.max(delta[:,:,1],delta[:,:,2]))
 protect=cv.dilate(mx,None)>16
 mean=cv.addWeighted(left,1-w,right,w,0)
 return (cv.copyTo(left,protect.astype('uint8'),mean.copy()),cv.copyTo(right,protect.astype('uint8'),mean))
def compatible(l,r):
 return map(list,zip(*(correct(a,b,i)for i,(a,b)in enumerate(zip(l,r)))))

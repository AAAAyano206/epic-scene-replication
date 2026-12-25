"""Matched-coordinate cutouts of original-size glass tests and tyre/underpanel inspections."""
from publish import *
def crop(tag,i,x,y,w,h,s):
 im=read(tag,i)
 a=im[y:y+h,x:x+w]
 assert a.shape[:2]==(h,w)
 return label(a,s)
sheet([crop(g,i,x,y,582,195,g.upper()+'   /   '+str(i)+'   1:1')for i,x,y in [(1,509,348),(3,539,358)] for g in ['r35','r35b']],'transmission',2)
sheet([crop(g,i,x,y,608,344,s)for g,i,x,y,s in [
 ('low',4,399,301,'Tire / inspection'),('cabin',1,416,202,'Front glass / inspection'),
 ('low',5,419,194,'Rejected underside'),('check',5,419,194,'Bounded underside')
]],'underbody',2)

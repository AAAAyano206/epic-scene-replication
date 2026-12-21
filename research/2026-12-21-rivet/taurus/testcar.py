"""Evaluate the candidate inside the same scene, without changing any saved poses."""
from pathlib import Path
import sys,os
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'stage'))
from production import *
os.environ['TAURUS']='1'
os.environ['BUCKLE']='1'
def sample():
 w,s=init()
 photos=[]
 for n in [1698*5,1460*5,HIT,HIT+72,HIT+124,HIT+177,HIT+203,HIT+345,HIT+555,HIT+689]:
  a=draw(w,s,n)
  photos.append(cv.resize(a,(494,229),interpolation=3))
 cv.imwrite(str(Q/'taurus-view.jpg'),np.vstack([np.hstack(photos[j:j+2])for j in range(0,10,2)]))
if __name__=='__main__':sample()

from production import *
os.environ['BUCKLE']='1';w,s=init()
cap=cv.VideoCapture(str(Q/'assets/city.mp4'))
def plate(k):
 cap.set(cv.CAP_PROP_POS_FRAMES,k)
 ok,packed=cap.read()
 data=cv.resize(np.dstack([packed[:312],packed[312:,:,1]]),(1344,624))
 return np.ascontiguousarray(data[::-1,:,[2,1,0,3]]).tobytes()
s.plate=plate
pairs=[]
for k in [0,72,124,177,203,300,512,688]:
 row=[]
 for status in [False,True]:
  s.has_bank=status;im=draw(w,s,HIT+k)
  row.append(im)
 delta=cv.absdiff(*row)
 print(k,round(delta.mean(),3),round(np.mean(delta.max(2)>5),4))
 pairs.append(np.hstack([cv.resize(x,(394,183),interpolation=3)for x in row]))
cv.imwrite(str(D/'evidence/background.jpg'),np.vstack(pairs),[cv.IMWRITE_JPEG_QUALITY,94])
cv.imwrite(str(Q/'bg.jpg'),np.vstack(pairs[:4]))

"""Half-size overview and full-size evidence crops. Original PNGs are never modified."""
from pack import *
def src(k,i):
 return cv2.imread(str(root/'frames'/k/f'{i:02}.png'))
def board(keys,indices,name,w=384):
 a=[]
 for k in keys:
  for i in indices:
   im=src(k,i)
   a.append(label(cv2.resize(im,(w,int(w*9/16)),interpolation=cv2.INTER_AREA),f"{k.upper()}  /  {i:02}"))
 save(name,grid(a,len(indices)))
def cropboard():
 a=[]
 for k in ['r28','r31','fixedsun','r32','consensus']:
  for i,x,y in [(1,724,278),(2,466,512),(5,724,586),(6,657,402)]:
   a.append(label(src(k,i)[y-108:y+108,x-167:x+167],f"{k.upper()}  /  {i:02}"))
 save('parts',grid(a,4))
if __name__=='__main__':
 board(['r27','r28','r29','r30','r31','r32'],[2,5,6],'rounds')
 board(['finalcloud','finalsun','finaldusk'],[2,3,5],'lights')
 cropboard()

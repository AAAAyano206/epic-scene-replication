from pathlib import Path
import cv2,numpy as np
D=Path(__file__).resolve().parents[1]
ims=[]
for i,x,y in [(4,1703,827),(5,1024,835),(8,330,812)]:
 a=[]
 for mode in ['brstamp','r15']:
  aa=cv2.imread(str(D/'frames'/mode/f'{i:02}.png'));a.append(aa[y-87:y+85,x-188:x+188])
 m=cv2.imread(str(D/'frames/brstamp'/f'material{i}.png'),0)[y-87:y+85,x-188:x+188]
 for v in [31,32,33,40]:print(i,v,int((m==v).sum()),end=' / ')
 print()
 c=cv2.applyColorMap((m*5).astype('uint8'),cv2.COLORMAP_OCEAN)
 a.append(c)
 ims.append(np.hstack(a))
cv2.imwrite(str(D/'proof/plate15.jpg'),np.vstack(ims),[1,98])

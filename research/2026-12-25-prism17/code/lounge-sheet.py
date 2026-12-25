from pathlib import Path
import numpy as np,cv2
d=Path(__file__).resolve().parents[1]
rows=[]
for k in ['pr19','trim','bounce','upholstery','keyed','r25']:
    if k=='r25' and not (d/'frames/r25').exists():continue
    pair=[]
    for i,x,y in [(1,726,481),(2,814,464)]:
        p=d/f'frames/pr24/{i:02}.png' if k=='upholstery' else d/f'frames/{k}/{i:02}.png' if k in ['pr19','r25'] else d/f'checks/p24{k}{i}-0{i}.png'
        a=cv2.imread(str(p))[y:y+240,x:x+600].copy()
        cv2.putText(a,k,(10,22),0,.59,(0,210,230),2,cv2.LINE_AA);pair.append(a)
    rows.append(np.hstack(pair))
cv2.imwrite(str(d/'proof/lounge.jpg'),np.vstack(rows),[1,97])

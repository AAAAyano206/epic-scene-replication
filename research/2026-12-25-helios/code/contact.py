"""Build an index from intact originals and provide 1:1 crops for review."""
from pathlib import Path
import sys,cv2,numpy as np,hashlib,json
root=Path(__file__).resolve().parents[1]
K=root/'frames';S=root/'proof'
def label(im,t):
    cv2.putText(im,t,(14,32),cv2.FONT_HERSHEY_SIMPLEX,.7,(19,19,19),3,cv2.LINE_AA)
    cv2.putText(im,t,(14,32),cv2.FONT_HERSHEY_SIMPLEX,.7,(245,245,245),1,cv2.LINE_AA)
    return im
def image(key,i):
    im=cv2.imread(str(K/key/f'{i:02}.png'))
    assert im.shape==(1152,2048,3)
    return im
def save(f,rows):
    cv2.imwrite(str(S/f),np.vstack([np.hstack(row) for row in rows]),[cv2.IMWRITE_JPEG_QUALITY,96])
angles=[0,38,90,142,180,270,318,221]
for k in sys.argv[1:]:
    nums=sorted(int(f.stem) for f in (K/k).glob('??.png'))
    out=[label(cv2.resize(image(k,i),(800,450),interpolation=cv2.INTER_AREA),f'{angles[i-1]} deg  /  {k}') for i in nums]
    save(k+'.jpg',[out[j:j+2] for j in range(0,len(out),2)])
records=[]
for p in sorted(K.glob('*/??.png')):
    r=json.loads(p.with_suffix('.json').read_text())
    if 'source_sha256' in r:assert r['source_sha256']==hashlib.sha256((K/r['source']/p.name).read_bytes()).hexdigest()
    records.append(dict(file=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),seconds=r['seconds']))
(root/'inventory.json').write_text(json.dumps(records,indent=1)+'\n')
if __name__=='__main__' and len(sys.argv)>1:
    modes=sys.argv[1:]
    rows=[]
    for m in modes:
        if not (K/m/'05.png').exists():continue
        rows.append([label(image(m,i)[y:y+h,x:x+w].copy(),m if i==2 else str(angles[i-1])) for i,x,y,h,w in [(2,824,697,343,378),(3,1332,664,343,428),(1,730,460,343,525),(5,695,589,343,638)]])
    if rows:save(modes[-1]+'-compare.jpg',rows)

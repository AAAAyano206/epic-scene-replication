"""Inspection sheets and local measurements. No image is used as a final render."""
import sys,cv2,numpy as np, json,hashlib
from pathlib import Path
p=Path(__file__).resolve().parent.parent
r=p/'frames'
def rgb(f):return cv2.imread(str(f),cv2.IMREAD_COLOR)[:,:,::-1].astype('int16')
def red(x):return (x[:,:,0]>90)&(x[:,:,0]-x[:,:,1]>60)&(x[:,:,0]-x[:,:,2]>60)
def roi(x):return x[397:440,600:656]
def marker(x):return [int(red(roi(x)).sum()),int((roi(x).min(2)>140).sum())]
def sheet(name,folder):
    files=sorted((r/folder).glob('??.png'));assert len(files)==6
    a=[cv2.resize(cv2.imread(str(f)),(800,450),interpolation=cv2.INTER_AREA) for f in files]
    out=np.zeros((3*450+12,1600+6,3),'uint8')+19
    for i,x in enumerate(a):
        y,z=divmod(i,2);out[y*456:y*456+450,z*806:z*806+800]=x
    cv2.imwrite(str(p/(name+'.jpg')),out,[cv2.IMWRITE_JPEG_QUALITY,95])
def summarize(folder):
    files=sorted((r/folder).glob('??.png'))
    print(folder,len(files),round(sum(json.loads(f.with_suffix('.json').read_text())['seconds'] for f in files),2),[marker(cv2.resize(rgb(f).astype('float32'),(1024,576),interpolation=cv2.INTER_AREA)) for f in files if f.stem=='04'])
if __name__=='__main__':
    for s in sys.argv[1:]:
        summarize(s)
        if len(list((r/s).glob('??.png')))==6:sheet(s.replace('/','-'),s)

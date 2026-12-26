"""Lossless copy of generated PNGs, contact sheets and checksums. No reference photos."""
from pathlib import Path
import cv2 as cv,numpy as np,hashlib,json,shutil,sys
ROOT=Path(__file__).resolve().parents[1]
def add(data,source,tag,kind):
    src=data/'out'/source
    if kind=='pred':src=src/'pred'
    files=sorted(src.glob('test-??.png' if kind=='test' else '??.png'))
    assert len(files)==6,(tag,files)
    out=ROOT/'frames'/tag;out.mkdir(exist_ok=True,parents=True)
    rows=[]
    for f in files:
        shutil.copyfile(f,out/f.name)
        a=cv.imread(str(f));h,w=a.shape[:2]
        rows.append(cv.resize(a,(560,int(round(h*560/w))),interpolation=cv.INTER_AREA))
    grid=np.vstack([np.hstack(rows[i:i+2]) for i in (0,2,4)])
    assert cv.imwrite(str(ROOT/'proof'/f'{tag}.jpg'),grid,[1,94])
    if kind!='test':
        for name in ['train','fit','scores','contact']:
            f=src/(name+'.json')
            if f.exists():shutil.copyfile(f,ROOT/'log'/f'{tag}.json')
def update():
    items=[]
    for pat in ['frames/*/*.png','proof/*.jpg']:
        for f in sorted(ROOT.glob(pat)):
            a=cv.imread(str(f),-1);h,w=a.shape[:2]
            items.append(dict(path=f.relative_to(ROOT).as_posix(),width=w,height=h,sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
    (ROOT/'inventory.json').write_text(json.dumps(items,indent=1)+'\n')
if __name__=='__main__':
    for arg in sys.argv[2:]:add(Path(sys.argv[1]),*arg.split(':'))
    update()

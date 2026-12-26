"""Archive six unaltered PNGs per branch, make contact sheets and a manifest."""
from pathlib import Path
import cv2 as cv,numpy as np,sys,json,hashlib,shutil
root=Path(__file__).resolve().parents[1]
def build(src):
    names=[]
    for line in (root/'log/gallery.txt').read_text().splitlines():
        if not line.strip():continue
        srcname,slug=line.split()
        srcdir=src/'out'/srcname
        target=root/'frames'/slug;target.mkdir(exist_ok=True,parents=True)
        rows=[]
        for i in range(1,7):
            a=srcdir/f'{i:02}.png'
            shutil.copyfile(a,target/a.name)
            b=cv.imread(str(a))
            w=740;im=cv.resize(b,(w,round(b.shape[0]*w/b.shape[1])),interpolation=cv.INTER_AREA)
            cell=cv.copyMakeBorder(im,0,36,0,0,cv.BORDER_CONSTANT,value=(23,20,16))
            tag=('FRONT 0','FRONT +45','SIDE +90','REAR +135','REAR 180','SIDE -90')[i-1] if slug[:3]!='r51' else ('FRONT','SECTION','UNDERBODY','CABIN','FRONT WHEEL','REAR')[i-1]
            if slug.startswith('r53-zoom') or slug.startswith('r53-macro') or slug in ('r55-macro','r56-macro'):
                tag=('FRONT WHEEL','FRONT CONTACT','FRONT OBLIQUE','REAR WHEEL','REAR CONTACT','REAR OBLIQUE')[i-1]
            if slug in ('r55-cab','r56-cab','r56-cab-base','r57-cab','r58-cab','r58-initial-cab'):
                tag=('WINDSCREEN','DRIVER SIDE','INSIDE','PASSENGER SIDE','HEADLAMP','TAIL LIGHT')[i-1]
            cv.putText(cell,'%02d   %s'%(i,tag),(15,len(cell)-11),cv.FONT_HERSHEY_DUPLEX,.53,(235,235,225),1,cv.LINE_AA)
            cv.putText(cell,slug.upper(),(w-195,len(cell)-11),0,.56,(163,196,167),1,cv.LINE_AA)
            rows.append(cell)
        assert cv.imwrite(str(root/'proof'/(slug+'.jpg')),np.vstack([np.hstack(rows[j:j+2])for j in range(0,6,2)]),[1,95])
        rec=[json.loads(f.read_text())for f in sorted(srcdir.glob('render*.json'))]
        assert sorted(i[0] for q in rec for i in q['seconds'])==list(range(1,7))
        (root/'log'/(slug+'.json')).write_text(json.dumps(rec,indent=1)+'\n')
        names.append(slug)
    imgs=[]
    for pat in ('frames/*/*.png','proof/*.jpg'):
        for p in sorted(root.glob(pat)):
            b=cv.imread(str(p),-1)
            assert b is not None and b.std()>5
            imgs.append(dict(path=str(p.relative_to(root)),width=b.shape[1],height=b.shape[0],sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    (root/'inventory.json').write_text(json.dumps(imgs,indent=1)+'\n')
    jobs={p.stem:dict(zip(['exit','wall_seconds','gpu'],map(int,p.read_text().split())))for p in sorted((src/'log').glob('*.rc')) if p.stem.startswith('probegs') or (p.stem=='donor' and (root/'log/paint.json').exists()) or any(p.stem.startswith(line.split()[0]) for line in (root/'log/gallery.txt').read_text().splitlines() if line.strip())}
    for key,job in jobs.items():
        job['server']='A' if key in {'audit123','audit123b','clear123','clear456','control123','control456','separate123','separate456','verify135'} else 'B'
    (root/'log/jobs.json').write_text(json.dumps(jobs,indent=1)+'\n')
    print(names,len(imgs))
if __name__=='__main__':build(Path(sys.argv[1]))

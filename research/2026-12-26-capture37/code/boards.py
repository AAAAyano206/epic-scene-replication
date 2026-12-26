"""Copy unchanged renders, assemble labelled proof sheets, and hash the public delivery."""
from pathlib import Path
import sys,hashlib,json,shutil
import numpy as np
import cv2 as cv
BASE=Path(__file__).resolve().parents[1]
ORDER=['blue-metallic-paint','red-metallic-paint','silver-metallic-paint','chrome-steel','neoprene-rubber','pure-rubber']
def put(path,im):
    path.parent.mkdir(parents=True,exist_ok=True)
    assert cv.imwrite(str(path),im,[cv.IMWRITE_JPEG_QUALITY,94])
def read(path):
    im=cv.imread(str(path));assert im is not None,path
    return im
def write(path,doc):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(doc,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def rawcopy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dst)
    assert src.read_bytes()==dst.read_bytes()
def label(a,x,y,txt,size=.55,color=(236,237,244)):
    cv.putText(a,txt,(x,y),cv.FONT_HERSHEY_SIMPLEX,size,color,1,cv.LINE_AA)
def sheet(path,title,subtitle,rows,names,labels,w,h):
    W=(w+12)*len(names)+32; H=112+len(rows)*(h+40)+16
    a=np.full((H,W,3),(27,23,20),np.uint8)
    label(a,20,34,title,.81,(176,230,255));label(a,20,61,subtitle,.51)
    for j,n in enumerate(names): label(a,22+(w+12)*j,96,n,.52,(186,188,190))
    for i,row in enumerate(rows):
        for j,p in enumerate(row):
            x,y=22+(w+12)*j,108+(h+40)*i
            im=p if isinstance(p,np.ndarray)else read(p)
            a[y:y+h,x:x+w]=cv.resize(im,(w,h),interpolation=cv.INTER_AREA)
            label(a,x,y+h+23,labels[i][j],.48)
    put(path,a)
def material(u,tag,round_id):
    table=[];rows=[];names=[]
    for m in ORDER:
        key=tag+'-'+m;f=u/'out'/key;dest=BASE/'frames'/round_id/m
        rc,sec,gpu=map(int,(u/'log'/(key+'.rc')).read_text().split());assert rc==0
        q=json.loads((f/'metrics.json').read_text())
        item=dict(material=m,node='A' if m==ORDER[-1] else 'B',gpu=gpu,wall_s=sec,rc=rc)
        item['scores']=q['comparison'];table.append(item)
        rawcopy(f/'metrics.json',BASE/'log'/round_id/(m+'.json'))
        for light in ['a','b']:
            filename='preview_light_'+light+'.png'
            rawcopy(f/filename,dest/filename)
        rows.append([dest/'preview_light_a.png',dest/'preview_light_b.png'])
        names.append(m.replace('-',' ').title())
    write(BASE/'log'/(round_id+'.json'),table)
    for i,key in enumerate(['a','b']):
        sheet(BASE/'proof'/(round_id+('' if not i else '-b')+'.jpg'),
              'P1  /  '+round_id.upper()+'     MATERIAL STUDIES     /     LIGHT '+key.upper(),
              'Measured MERL reflectance   /   learned response   /   exposure per material',
              [[x[i]for x in rows[:3]],[x[i]for x in rows[3:]]],['01   /   '+tag,'02   /   '+tag,'03   /   '+tag],
              [names[:3],names[3:]],348,348)
def inventory():
    entries=[]
    for folder in ['frames','proof']:
        for f in sorted((BASE/folder).rglob('*')):
            if f.suffix not in ('.png','.jpg'):continue
            h,w=read(f).shape[:2]
            entries.append(dict(path=f.relative_to(BASE).as_posix(),sha256=hashlib.sha256(f.read_bytes()).hexdigest(),width=w,height=h,bytes=f.stat().st_size))
    write(BASE/'inventory.json',entries)
    print('frames',sum(e['path'].startswith('frames/') for e in entries),'published images',len(entries))
if __name__=='__main__':
    material(Path(sys.argv[1]),sys.argv[2],sys.argv[3])
    inventory()

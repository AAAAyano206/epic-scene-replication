"""Preserve the original renders and provide consistent, explicitly cropped proofs."""
import cv2 as cv,numpy as np,sys,hashlib,shutil,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
src=Path(sys.argv[1])
def copy(f,d):
    d.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(f,d)
def jpg(name,im):
    assert cv.imwrite(str(root/'proof'/(name+'.jpg')),im,[1,96])
def item(tag,name,selected=False):
    directory=src/'out'/tag;dest=root/'frames'/name;dest.mkdir(exist_ok=True,parents=True)
    ims=[]
    for i in range(1,7):
        f=directory/f'{i:02d}.png'
        im=cv.imread(str(f),-1);assert im is not None
        copy(f,dest/f.name)
        if im.shape[2]==4:
            im=(im[:,:,:3].astype('f')+99.*(1-im[:,:,3:]/255)).clip(0,255).astype('uint8')
            im=im[48:442,36:764]
        else:
            assert im.shape==(600,800,3)
            im=im[248:600,:] if name.startswith('r50') else im[248:600,36:764]
        ims.append(im)
    copy(directory/('report.json' if (directory/'report.json').exists() else 'train.json'),root/'log'/(name+'.json'))
    if selected:
        labels=['FRONT    0','FRONT  +45','SIDE   +90','REAR  +135','REAR   180','SIDE   -90']
        cells=[]
        for k,im in enumerate(ims):
            tile=cv.copyMakeBorder(im,0,35,0,0,cv.BORDER_CONSTANT,value=(28,23,21))
            cv.putText(tile,'0%d    %s deg'%(k+1,labels[k]),(12,len(tile)-11),cv.FONT_HERSHEY_DUPLEX,.53,(228,232,225),1,cv.LINE_AA)
            cv.putText(tile,'P1    /    '+name.upper(),(540,len(tile)-11),0,.51,(156,191,178),1,cv.LINE_AA)
            cells.append(tile)
        jpg(name,np.vstack([np.hstack(cells[j:j+2])for j in range(0,6,2)]))
    return ims
def inventory():
    report=[]
    for pat in ['frames/*/*.png','proof/*.jpg']:
        for p in sorted(root.glob(pat)):
            im=cv.imread(str(p),-1)
            report.append(dict(file=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                width=im.shape[1],height=im.shape[0],channels=im.shape[2]))
    (root/'inventory.json').write_text(json.dumps(report,indent=1)+'\n')
    print(len(report),'images')
def jobs():
    records={f.stem:dict(zip(['rc','wall_seconds','device_index'],map(int,f.read_text().split()))) for f in sorted((src/'log').glob('*.rc'))}
    (root/'log/jobs.json').write_text(json.dumps(records,indent=1)+'\n')
if __name__=='__main__':
    for tag in ('fixed','pose','dir','sharp','dense','dirlong'):
        item(tag,'field-'+tag,tag=='dense')
    for tag in ('fixed','dirlong','sharp','dense'):
        item('road-'+tag,'r44' if tag=='dense' else 'r44-'+tag,tag in ['dense','fixed'])
    for arg in sys.argv[2:]:
        data,name,board=arg.split(':');item(data,name,int(board))
    jobs();inventory()

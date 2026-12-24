"""Regions come from the geometry, never from the output under test."""
from proof import *
def measures(folder,i):
    path=r/folder/f'0{i}.png'
    if not path.is_file():return
    im=rgb(path).astype('float32')
    im=cv2.resize(im,(1024,576),interpolation=cv2.INTER_AREA)
    gray=im@np.array([.2126,.7152,.0722])
    ids=rgb(p/'maps'/f'id{i}.png')
    fg=ids.max(2)>0
    cal=(ids[:,:,0]>207)&(ids[:,:,1]<10)&(ids[:,:,2]<10)
    tire=(ids[:,:,0]>210)&(ids[:,:,1]>126)&(ids[:,:,1]<198)&(ids[:,:,2]<92)
    shadow=cv2.imread(str(p/'maps'/f'shadow{i}.png'),0)/255
    def dilate(m,d):return cv2.dilate(m.astype('uint8'),np.ones((2*d+1,2*d+1),'uint8'))>0
    # Use shadow cores and neighbouring clear pavement on the same rows.
    dark=(shadow>.55)&~dilate(fg,4)
    bright=dilate(dark,39)&~dilate(fg,6)&(shadow<.08)&dark.any(1)[:,None]
    parts=dict(dark=dark,clear=bright,paint=ids[:,:,2]>238,glass=ids[:,:,1]==219,tire=tire,brake=cal)
    a=dict(group=folder,view=i,counts={k:int(v.sum()) for k,v in parts.items()},luma={k:[round(float(t),1) for t in np.percentile(gray[v],[10,50,90])] if v.any() else None for k,v in parts.items()})
    if cal.any():
        a.update(brake_red=int((red(im)&cal).sum()),brake_hot=int(((gray>202)&cal).sum()),tire_red=int((tire&red(im)).sum()))
    return a
def check(folders):
    out=[]
    for folder in folders:
        items=[q for i in range(1,7) if (q:=measures(folder,i))]
        out+=items
        print(folder,[(j['view'],j['brake_red'],j['brake_hot'],j['tire_red']) for j in items if 'brake_red' in j])
    (p/'lighting.json').write_text(json.dumps(out,indent=1)+'\n')
    for item in out:
        if item['group'] in ['identity','sun/sample']:
            print(item['group'],item['view'],item['counts']['dark'],item['counts']['clear'],item['luma']['dark'],item['luma']['clear'])
if __name__=='__main__':check(sys.argv[1:])

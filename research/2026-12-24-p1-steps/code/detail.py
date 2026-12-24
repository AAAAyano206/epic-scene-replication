"""Localized second conditioning branch inside the sampler. No upsampling or patch overlay."""
from pathlib import Path
import json,sys
import numpy as np
from PIL import Image,ImageFilter
from runtime import render_jobs
dest,views,seed,scale,scale_weight,*extras=sys.argv[1:]
strength=float(scale_weight)
scale=int(scale)
out=Path('out')/dest/'sample'
out.mkdir(parents=True,exist_ok=False)
cache=Path('out')/dest/'controls'
cache.mkdir(exist_ok=True)
prefix=json.loads(Path('prompts.json').read_text())['yard']
parts=json.loads(Path('part-cues.json').read_text())
jobs=[]
for j in map(int,views):
    size=(1024*scale,576*scale)
    a=np.array(Image.open(f'maps/id{j}.png')).astype('int32')
    cal=(a[:,:,0]>208)&(a[:,:,1]<10)&(a[:,:,2]<10)
    masks=[]
    if cal.any():
        m=Image.fromarray(cal.astype('uint8')*255).filter(ImageFilter.MaxFilter(35)).filter(ImageFilter.GaussianBlur(6))
        masks.append(('brake',m))
    if j in (4,5):
        y,x=np.ogrid[:576,:1024]
        if j==4:s=((x-847)/110)**2+((y-362)/28)**2
        else:s=((x-512)/145)**2+((y-345)/30)**2
        masks.append(('emblem',Image.fromarray((np.clip((1.1-s)*3,0,1)*255).astype('uint8'))))
    if 'interior' in extras and j!=5:
        # Only above the belt line. Avoid headlamp lenses and rear engine window.
        x0,x1,bottom={1:(337,688,342),2:(259,698,350),3:(390,634,341),
                      4:(305,502,351),6:(389,635,341)}[j]
        y,x=np.ogrid[:576,:1024]
        inside=(a[:,:,1]==219)&(x>=x0)&(x<=x1)&(y<bottom)
        m=Image.fromarray(inside.astype('uint8')*255).filter(ImageFilter.GaussianBlur(2))
        masks.append(('interior'+str(j),m))
    if 'exhaust' in extras and j in (4,5):
        y,x=np.ogrid[:576,:1024]
        centers=[(797,409,18),(906,405,15)] if j==4 else [(412,409,23),(612,409,23)]
        s=np.minimum.reduce([((x-u)/d)**2+((y-v)/22)**2 for u,v,d in centers])
        masks.append(('exhaust',Image.fromarray((np.clip(1.7-s,0,1)*255).astype('uint8'))))
    regions=[]
    for k,m in masks:
        file=cache/f'{j}-{k}.png'
        m.resize(size,Image.Resampling.BILINEAR).save(file)
        regions.append(dict(prompt=parts[k],mask=str(file),weight=(1.75 if k.startswith('interior') else (2.4 if k=='exhaust' else strength))))
    jobs.append(dict(prompt=prefix[j-1],width=size[0],height=size[1],seed=int(seed),
        out=str(out/f'0{j}.png'),model='turbo-bf16',encoder='bf16',
        depth=('conds/rays-depth/' if 'rays' in extras else 'conds/yard-depth/')+f'depth_0{j}.png',strength=1.,regions=regions))
if 'envelope' in extras:
    from envelope import constrained
    constrained(jobs)
else:
    render_jobs(jobs)

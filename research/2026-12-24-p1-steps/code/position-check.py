"""A post-hoc disqualifier for split red blobs. Never a proof of correct occlusion."""
from proof import *
# From tyre bounding boxes and visible hub centers on the neutral baseline.
# Direction gives the main caliper side, not a statement about parking brake design.
hubs={2:[(508,455,55,81,1)],3:[(294,411,63,62,1),(779,411,67,64,-1)],
      4:[(552,457,56,88,-1)],6:[(245,411,67,64,1),(728,412,64,60,-1)]}
items=[]
for group in ['loop','fine','region','cabin','rays','sealed']:
    for i,wheels in hubs.items():
        name={'loop':f'loop{i}-{i}-1','fine':f'fine{i}-{i}-1','region':'region-'+('p' if i in (2,3) else 'q'),'cabin':f'cabin{i}','rays':f'rays{i}','sealed':f'sealed{i}'}[group]
        f=r/name/'sample'/f'0{i}.png'
        if not f.is_file():continue
        a=cv2.resize(rgb(f).astype('float32'),(1024,576),interpolation=cv2.INTER_AREA)
        m=red(a)
        y,x=np.ogrid[:576,:1024]
        for n,(u,v,rx,ry,sign) in enumerate(wheels):
            active=m&(((x-u)/rx)**2+((y-v)/ry)**2<.79)
            same=int((active&((x-u)*sign>=.13*rx)).sum())
            opposite=int((active&((x-u)*sign<-.13*rx)).sum())
            # Boundary is explicitly calibrated after the first counterexample.
            state='wrong-side' if opposite>max(24,.12*same) else ('absent' if same<24 else 'inspect')
            items.append(dict(folder=name,view=i,wheel=n+1,same=same,opposite=opposite,result=state))
    print(group,[(t['view'],t['same'],t['opposite'],t['result']) for t in items if t['folder'].startswith(group)])
(p/'results/wheel-check.json').write_text(json.dumps(items,indent=1)+'\n')

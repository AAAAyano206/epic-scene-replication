"""Local photometric integration of projected metalwork into a generated take, at original time."""
from guide import source,writer,soft,load,dil,d,o,s
import numpy as np,cv2 as cv,sys,json,csv
def palette(p):
    c=cv.VideoCapture(str(p))
    values=np.vstack([c.read()[1][::15,::15].copy() for _ in range(96)])
    return np.percentile(values,[1,5,20,50,80,95,99],axis=(0,1))
def filmcurve(p):
    reference=d.parent/'2026-12-21-fourway/outputs/c3.mp4'
    a,b=palette(p),palette(reference)
    levels=np.arange(256);lut=[]
    for k in range(3):
        y=np.interp(levels,[0,*a[:,k],255],[0,*b[:,k],255])
        lut.append(levels+.51*np.clip(y-levels,-19,19))
    return np.asarray(lut).T.astype('f').reshape(1,256,3)
def grade(label,target,folder=o,physical=s,stage=d/'outputs',audit=d/'evidence',spec=.21):
    iid,identity,parts,occlusion=[load(k,folder) for k in ('ids','identity','parts','ao')]
    base=source(physical/'base-120.mp4');frame=source(stage/(label+'.mp4'))
    mirror=source(folder/'reflection.mp4')
    curve=filmcurve(stage/(label+'.mp4'))
    refit=physical.name=="refit"
    if refit:
        from scour import add
        prior=source(d/'seat/base-120.mp4')
        data=np.load(folder/'scour.npz')
        sparks,marks=data['heat'],data['scratch']
        prior_road=source(stage/'seat.mp4')
    out=writer(stage/(target+'.mp4'));rows=[]
    for n in range(96):
        rgb=cv.LUT(frame(n),curve)
        plate=base(5*n).astype('f');ref=mirror(n).astype('f')
        m=iid[n];q=identity[n];p=parts[n]
        near=occlusion[n].astype('f')/255.
        vehicle=m==4;ground=m==5
        # Match low-frequency scene illumination while retaining source material boundaries.
        reference=plate*np.array([.926,.947,.966],dtype='f')
        if refit:
            old=prior(5*n).astype('f')
            road=prior_road((5*n+2)//4).astype('f')
            # Correct visible surface changes from the rate solve, without replacing
            # an entire frame or resetting the generated appearance.
            if 218<=5*n<234:
                delta=plate-old
                changed=np.max(abs(delta),axis=2)>9
                response=soft(dil(changed&vehicle,2),.98)
                rgb+=delta*response[:,:,None]*.84
                rgb=np.clip(rgb,0,255)
        offset=soft(rgb-reference,6.)
        textured=reference+.56*np.clip(offset,-28,28)
        mask=np.zeros(m.shape,'f')
        for wheel in range(1,5):
            mask[q==wheel]=.91
        mask[(q>=5)&(q<=8)]=.68
        mask[q==9]=.25
        mask[q==11]=.52
        mask[q==10]=1.
        mask[m==9]=.87
        mask[m==11]=.69
        if refit:
            # Preserve generated lighting on rims and floor. Do not restore a second
            # low-frequency silhouette along the pavement.
            textured=reference+np.clip(offset,-54,48)*.85
            mask[(q>=5)&(q<=8)]=.52
            mask[q==9]=.15
        mask=soft(mask,.85)
        rgb+=mask[:,:,None]*(textured-rgb)
        # Same-frame mirrored scene on the road, attenuated by recorded occlusion and asphalt texture.
        g=soft(ground,.92)
        value=cv.cvtColor(rgb,cv.COLOR_BGR2GRAY)
        occl=soft(near,1.45)
        # Keep the gain stable for every frame and protect white lane markings/highlights.
        protect=np.clip((214.-value)/96.,0.,1.)
        diff=ref-soft(ref,12.)
        glint=np.clip((ref-112.)*.59+diff*.39,-68,53)
        rgb+=glint*(spec*protect*g)[:,:,None]
        contact=soft((near>.72).astype('f')*near,2.1)
        exposure=1.-protect*g*(.26*occl+.42*contact)
        if refit:
            dark=soft(road,6.)-soft(rgb,6.)
            patch=soft(dil(vehicle,62),14.)*g
            rgb+=np.clip(dark,-7.,25.)*patch[:,:,None]*.46
            exposure=1.-protect*g*(.04*occl+.25*contact)
        rgb*=exposure[:,:,None]
        # Restore only high-frequency hot fragments from this same 120 Hz sample.
        b,h,r=cv.split(plate)
        y,x=np.where(vehicle)
        region=np.zeros_like(vehicle)
        region[max(0,y.max()-54):,max(0,x.min()-180):x.max()+35]=1
        heat=(r>143)&(h>64)&(r-b>54)&(r-soft(r,2.)>32)&ground&region
        bright=heat*np.clip((r-100.)/154.,0.,1.)
        glow=bright+.75*soft(bright,1.15)+.8*soft(bright,3.4)
        rgb+=glow[:,:,None]*np.array([20,86,150],dtype='f')
        if refit:rgb=add(rgb,sparks[n],marks[n])
        out.stdin.write(np.clip(rgb+.5,0,255).astype('uint8').tobytes())
        rows.append([n,n*5,*[int((q==k).sum()) for k in (1,2,3,4,10)],int((contact>.4).sum()),int(heat.sum()),round(float((mask>.55).mean()),5)])
    out.stdin.close();assert out.wait()==0
    with (audit/(target+'-areas.csv')).open('w') as file:
        w=csv.writer(file,lineterminator='\n')
        w.writerow('frame tick rear_left rear_right front_left front_right number_plate contact hot_pixels local_fraction'.split());w.writerows(rows)
    (audit/(target+'-curve.json')).write_text(json.dumps({'input':label,'target':'c3','strength':.51,'reflection':spec,'bgr_lut':curve[:,0].round(2).tolist()})+'\n')
if __name__=='__main__':grade(*sys.argv[1:])

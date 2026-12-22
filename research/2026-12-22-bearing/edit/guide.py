"""Align Cosmos texture to the actual vehicle and ground at each H3 exposure."""
from pathlib import Path
import cv2 as cv,numpy as np,sys,subprocess as sp,json
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
import os
seated=os.getenv('BEARING_SEAT')=='1'
refit=os.getenv('BEARING_REFIT')=='1'
s=d/('refit' if refit else 'seat' if seated else 'dynamics');o=d/('fitted' if refit else 'seated' if seated else 'inputs')
inputs=d/'inputs'
W,H=1344,624
def load(k,root=o):return np.load(root/(k+'-24.npz'))[k]
def source(path):
    cap=cv.VideoCapture(str(path))
    assert cap.isOpened(),path
    def at(n):
        while cap.get(cv.CAP_PROP_POS_FRAMES)<n:assert cap.grab()
        ok,b=cap.read();assert ok
        return cv.resize(b,(W,H),interpolation=cv.INTER_LANCZOS4)
    return at
def writer(path):
    return sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-an','-pix_fmt','yuv420p','-c:v','libx264','-crf','13','-threads','2','-preset','fast','-movflags','+faststart',str(path)],stdin=sp.PIPE)
def soft(a,r):return cv.GaussianBlur(a.astype('f'),(0,0),r)
def dil(a,r):
    return cv.dilate(a.astype('uint8'),np.ones((2*r+1,2*r+1),'uint8'))
def pad(x):
    return cv.copyMakeBorder(cv.resize(x,(448,208),interpolation=cv.INTER_AREA),24,24,0,0,cv.BORDER_CONSTANT)
def build(label,name):
    controls=o if name!="study-h3" else d.parents[1]/".runtime/bearing/index"
    structure=s if name!="study-h3" else d.parent/"2026-12-22-axle/structure/contact"
    ids,parts,serial,ao=[load(k,controls) for k in ('ids','parts','identity','ao')]
    photo=name!='pivot'
    cosmos=source(d/'outputs'/(label+'.mp4'));physical=source(structure/'base-120.mp4')
    reflection=source(controls/'reflection.mp4')
    enc=writer(inputs/(name+'.mp4'));fields=[];regions=[]
    for i in range(96):
        rgb=cosmos((i*5+2)//4).astype('f');base=physical(i*5).astype('f');m=ids[i];p=parts[i];q=serial[i]
        vehicle=(m>=1)&(m<=4);solid=(m==8)|(m==9);mech=(p>0)&(p<=3)
        weight=np.maximum.reduce([vehicle*.89,(m<4)*(m>0)*.96,solid*.99,dil(mech,3)*1.,(p==4)*.94])
        contrast=np.clip(base*np.array([1.10,1.038,1.01],dtype='f')-6,0,255)
        near=ao[i].astype('f')/255
        road=m==5
        if photo:
            # Mix the wet bridge specular term with the generated road, preserving lane markings.
            refl=reflection(i).astype('f')
            local=soft(refl,2)
            glint=np.clip((local-94)/110.,-.78,1.)
            rgb+=road[:,:,None]*(glint*23.-4.)
            warm=np.array([.90,.96,1.035],dtype='f')
            rgb*=warm
            contrast=np.clip(base*warm*1.08-5,0,255)
            weight=np.maximum(weight,(m==11)*.995)
            contrast[m==11]*=.77
            # Preserve the H3-compatible color of the unbroken rear shell while retaining geometry.
            weight[(q==12)&(p==5)]*=.92
        if name=='seated':
            # Carry low-frequency cool bridge illumination into warm metal without
            # pasting the silhouette of the different vehicle painted by Cosmos.
            shell=((q>=5)&(q<=8))|(q==12)|(m==3)
            low=soft(rgb,10.)-soft(contrast,10.)
            light=np.clip(low,-43,30)*.45
            light+=np.array([5.,1.,-5.],dtype='f')
            contrast+=light*shell[:,:,None]
            contrast=np.clip(contrast,0,255)
        blend=soft(weight,1.28)[:,:,None]
        out=rgb+(contrast-rgb)*blend
        out*=1-(.48 if photo else .36)*soft(near*road,2.4)[:,:,None]
        enc.stdin.write(np.clip(out,0,255).astype('uint8').tobytes())
        footprint=np.maximum.reduce([dil(vehicle,13)*217,dil(solid,8)*228,dil(mech,6)*255,dil(near>.61,6)*225])
        detail=np.maximum.reduce([dil(mech,7)*246,dil(p==4,4)*170,dil(m==8,7)*224,dil(m==9,8)*242,vehicle.astype('uint8')*90])
        if photo:
            for k in (1,2,3,4):
                detail=np.maximum(detail,dil(q==k,8)*255)
            detail=np.maximum.reduce([detail,dil((q==10)|(q==11),5)*255,dil(m==11,7)*228,dil(near>.7,4)*225])
        fields.append(pad(footprint));regions.append(pad(detail))
    enc.stdin.close();assert enc.wait()==0
    table=np.loadtxt(structure/('response-map.tsv' if name=='study-h3' else 'response-feedback.tsv'),skiprows=1)
    onset=181 if name=='study-h3' else int(json.loads((s/'solve.json').read_text())['first_plastic_response_frame' if seated else 'first_feedback_structure_response_frame'])
    np.savez_compressed(inputs/(name+'.npz'),condition=np.stack(fields+[fields[-1]]*11),mechanics=np.stack(regions+[regions[-1]]*11),events=np.array([14,16,25,round(onset/5),round(onset/5)+6],dtype='i'))
if __name__=='__main__':build(*sys.argv[1:])

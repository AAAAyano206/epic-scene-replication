"""Response at both the true and shifted footprint under matched interventions."""
from pathlib import Path
import cv2 as cv,sys,json,hashlib,numpy as np,subprocess as sp
D=Path(__file__).resolve().parents[1];G=D.parent/'g25-world';sys.path.insert(0,str(G/'programs'))
from measure import tracking_regions,sha
from deliver import slow
cv.setNumThreads(1)
def clip(name):
    raw=D/'runs'/(name+'.mp4');q=json.loads(raw.with_suffix('.json').read_text())
    assert q['sha256']==sha(D/'inputs'/(name+'.mp4')) and q['output_sha256']==sha(raw)
    assert q['status']=='completed' and q['params']['seed']=='9652242'
    out=D/'outputs'/raw.name
    sp.run(['ffmpeg','-v','error','-y','-threads','2','-i',str(raw),'-vf','crop=832:386:0:47:exact=1','-frames:v','120','-an','-c:v','libx264','-preset','veryfast','-threads','2','-crf','14','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],check=True)
    slow(out)
    return cv.VideoCapture(str(raw))
def main():
    keys=['base','local','offset'];caps=[clip(n) for n in keys]
    ids=np.load(D.parent/'world4/controls/geometry-100.npz')['ids']
    dx,dy=json.loads((D/'intervention.json').read_text())['shift']
    out=D/'outputs'/'three-way.mp4'
    enc=sp.Popen(['ffmpeg','-nostdin','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1872x324','-r','30','-i','-','-c:v','libx264','-threads','3','-crf','14','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],stdin=sp.PIPE)
    times=[0,18,33,49,50,55,64,87,119];sheet=np.zeros((226*len(times),3*416,3),np.uint8)
    controls=[cv.VideoCapture(str(D/'inputs'/(n+'.mp4'))) for n in ['base','local','offset']]
    frames=[]; labels=['BASE  /  FULL 100%', 'LOCAL  /  CONTACT', 'OFFSET  /  EMPTY ROAD']
    for i,(contact,car,bg) in enumerate(tracking_regions()):
        shift=cv.warpAffine(contact.astype('u1'), np.float32([[1,0,dx],[0,1,dy]]),(832,386),flags=cv.INTER_NEAREST)>0
        # The shifted measurement window only uses physically empty target pixels.
        shift &= bg
        far=bg & ~cv.dilate(shift.astype('u1'),np.ones((25,25),'u1')).astype(bool)
        wire=cv.resize((ids[i]==6).astype('f'),(832,386),interpolation=cv.INTER_AREA)>.05
        other=cv.resize(((ids[i]>0)&(ids[i]!=6)).astype('u1'),(832,386),interpolation=cv.INTER_NEAREST)
        wire &= ~cv.dilate(other,np.ones((7,7),'u1')).astype(bool)
        b,l,o=[v.read()[1][47:433]for v in controls]
        spot=(l!=b).any(2);empty=(o!=b).any(2)
        assert spot.sum()==empty.sum()
        rgb=[cap.read()[1][47:433] for cap in caps]
        row=dict(frame=i,contact_pixels=int(contact.sum()),shift_pixels=int(shift.sum()),cable_pixels=int(wire.sum()))
        panel=np.full((324,1872,3),(24,18,14),np.uint8)
        for j,(n,img) in enumerate(zip(keys,rgb)):
            d=cv.absdiff(img,rgb[0]).mean(2)
            z={k:round(float(d[m].mean()),6) if m.any() else None for k,m in [('contact',contact),('matched_contact',spot),('matched_empty',empty),('far',far),('other_car',car),('shift',shift),('cable',wire)]}
            z['changed_pixels']=int(np.count_nonzero(d))
            z['full']=round(float(d.mean()),6)
            edge=cv.Canny(cv.cvtColor(img,cv.COLOR_BGR2GRAY),35,95)
            z['cable_near_edge']=round(float((cv.dilate(edge,np.ones((5,5),'u1'))[wire]>0).mean()),5) if wire.sum()>=8 else None
            row[n]=z
            x=624*j;panel[34:,x:x+624]=cv.resize(img,(624,290),interpolation=cv.INTER_AREA)
            cv.putText(panel,labels[j],(x+14,23),cv.FONT_HERSHEY_DUPLEX,.55,(215,227,202),1,cv.LINE_AA)
            cv.putText(panel,f'F{i:03d}   {i/30:.3f}s',(x+461,23),cv.FONT_HERSHEY_DUPLEX,.52,(224,214,204),1,cv.LINE_AA)
        enc.stdin.write(panel.tobytes())
        if i in times:
            a=times.index(i)*226;sheet[a:a+216]=cv.resize(panel,(1248,216),interpolation=cv.INTER_AREA)
        frames.append(row)
    enc.stdin.close();assert enc.wait()==0
    slow(out);cv.imwrite(str(D/'outputs'/'review.jpg'),sheet)
    summary={}
    for k in keys:
        win={}
        for name,l,h in [('pre',0,49),('impact',49,68),('slide',68,120),('all',0,120)]:
            stats={}
            for q in ('contact','matched_contact','matched_empty','shift','far','other_car','full','cable_near_edge','cable'):
                xs=[a[k][q]for a in frames[l:h]if a[k][q] is not None]
                stats[q]=round(float(np.mean(xs)),5)if xs else None
                if q in ('cable_near_edge','contact','shift'):stats[q+'_frames']=len(xs)
            win[name]=stats
        summary[k]=dict(first_changed=next((a['frame']for a in frames if a[k]['changed_pixels']),None),windows=win)
        print(k,summary[k]['first_changed'],win['impact'],flush=True)
    evidence=dict(base_matches_g25=sha(D/'runs/base.mp4')==sha(G/'runs/lossless-100-a.mp4'),summary=summary,frames=frames)
    (D/'response.json').write_text(json.dumps(evidence,indent=1)+'\n')
if __name__=='__main__':main()

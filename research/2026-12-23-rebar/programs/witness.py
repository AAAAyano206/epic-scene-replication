"""Rigidly attached side inspection camera, no proxy plate or warping."""
import cv2 as cv,numpy as np,json,hashlib
from render import Scene,encoder,D,E,O,a,lens,body,pose
from review import slow
def stamp(f,text,x,y,color=(205,218,228),size=.56):
    cv.putText(f,text,(x,y),cv.FONT_HERSHEY_DUPLEX,size,color,1,cv.LINE_AA)
def main():
    import sys
    paired='nested' in sys.argv
    key='nested-side' if paired else 'witness'
    stage=Scene('nested' if paired else 'steel');s=stage.shader
    sky=lens.plate(2)
    stage.env.write(np.ascontiguousarray(sky[:,:,::-1]));stage.env.build_mipmaps();stage.env.use(0)
    stage.ctx.clear()
    s['K'].value=(1.50,3.23,0.,-.09) if paired else (1.74,3.75,0.,.075)
    s['neural'].write(np.tile(np.float32([1.,1.,1.,0.]),(8,1)).tobytes())
    eye=np.float32([-5.02,-.77,1.31]);forward=lens._unit(np.array([5.02,.77,-1.13]));right=lens._unit(np.cross(forward,[0,0,1]))
    r=np.float32([right,np.cross(forward,right),forward]);s['eye'].value=tuple(eye);s['camera'].write(r.T.copy())
    log=[];nmax=0.;writer=encoder(O/(key+'.mp4'),120);ref=None
    # Raise the entire local inspection assembly above the ground clipping plane.
    s['eye'].value=tuple(eye+[0,0,1.])
    for t,row in enumerate(a):
        m=body.deform_tick(stage.b,a,t,coupled=paired)
        panel=m['position_local'][m['old_damage']]
        if t==84:ref=panel.copy()
        if ref is not None:
            assert np.array_equal(ref,panel),t
        peak=max(row.p0,row.p1,row.p2,row.p3);force=sum(row[k]for k in ('n0','n1','n2','n3'))
        if t<198:assert peak==0
        log.append([t,len(panel),hashlib.sha256(panel.tobytes()).hexdigest(),float(row.door),float(force),float(peak)])
        stage.car(t);s['seconds'].value=t/120
        pic,mask=stage.draw([(1,1,np.eye(3),[0.,0.,1.])],0)
        frame=np.full((624,1344,3),(25,21,17),'u1')
        hit=pic[:,:,3]>0;frame[hit]=pic[hit,:3][:,::-1]
        stamp(frame,'REBAR    /    LOCAL SIDE VIEW',41,43,(166,220,226),.76)
        stamp(frame,'120 Hz      %03d / 479       %05.3f s'%(t,t/120),965,43)
        for j,(label,value,limit,color) in enumerate([('DOOR SET',row.door*1e3,220,(185,216,87)),('ROOF SET',peak*1e3,145,(111,179,245)),('ROOF LOAD',force/1000,190,(103,111,242))]):
            x=44+433*j
            stamp(frame,label,x,553,color)
            stamp(frame,'%6.1f %s'%(value,'kN' if j==2 else 'mm'),x+245,553)
            cv.rectangle(frame,(x,575),(x+382,582),(56,53,49),-1)
            cv.rectangle(frame,(x,575),(x+round(382*min(1,value/limit)),582),color,-1)
        writer.stdin.write(frame.tobytes())
        if t in [0,84,190,245]:cv.imwrite(str(E/f'{key}-{t}.jpg'),frame)
    writer.stdin.close();assert writer.wait()==0
    (E/('nested-local.json' if paired else 'local.json')).write_text(json.dumps({'columns':['tick','count','local_vertex_sha256','door_m','roof_N','peak_plastic_m'],'rows':log},indent=1)+'\n')
    (E/(key+'-audit.json')).write_text(json.dumps(slow(key),indent=1)+'\n')
    print('invariant ticks',len(log)-84,'vertices',len(ref))
if __name__=='__main__':main()

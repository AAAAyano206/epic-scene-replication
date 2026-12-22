"""Render dynamic body IDs, independent hub IDs and road visibility at exact H3 times."""
from pathlib import Path
import os,sys,subprocess as sp,csv,cv2 as cv,numpy as np
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1];root=D.parents[1]
old='--axle' in sys.argv
tmp=root/'.runtime/bearing/index';tmp.mkdir(exist_ok=True,parents=True)
dest=tmp if old else D/('fitted' if os.getenv('BEARING_REFIT')=='1' else 'seated' if os.getenv('BEARING_SEAT')=='1' else 'inputs')
dest.mkdir(exist_ok=True)
sys.path.insert(0,str(D.parent/'2026-12-22-axle/structure'))
os.environ.update(AXLE_SCRATCH=str(tmp),AXLE_OUTPUT_DIR=str(tmp),AXLE_EVENT_START='181',
    AXLE_CACHE_PATH=str(root/'.runtime/axle-contact/buckle-contact-driven.npz'),
    AXLE_STRUCTURE_PATH=str(root/'.runtime/axle-contact/structure-contact-driven.npz'))
import importlib.util
spec=importlib.util.spec_from_file_location("axle_render",D.parent/"2026-12-22-axle/structure/render.py")
scene=importlib.util.module_from_spec(spec);spec.loader.exec_module(scene)
def configure():
    if not old:
        from adapter import configure_scene
        configure_scene(scene)
    scene.prepare_runtime()
    stage=scene.prepare_project()
    os.environ.update(RIVET_ASSETS=str(scene.coupling.RUNTIME/'assets-root'),TAURUS='1',BUCKLE='1')
    sys.path.insert(0,str(scene.r.SOURCE_STAGE))
    import fixtures,production,project
    project.D=stage
    def drums(items,tick):
        for y in (12.,24.,36.,48.,60.):yield np.array([12.06,y,.492]),np.eye(3)
    fixtures.objects=drums
    path=stage/'stage/print.frag'
    code=path.read_text()
    before='c=vec3(float(id)/255.);'
    assert code.count(before)==1
    path.write_text(code.replace(before,'''
   int mech=0;
   int serial=0;
   if (type==2) {
      if (mat==4 || mat==5){
          mech=(mat==4 ? 1 : 2);
          // Fixed by source wheel pivot, independent of screen orientation or occlusion.
          serial=1+(base.x>0.?1:0)+(base.y>0.?2:0);
      }else if(mat==3){mech=4;serial=9;}
      else if(mat==15){mech=(local.z<-.20 ? 3 : 5);serial=10;}
      else if(mat==9){mech=(local.z<-.20 ? 3 : 5);serial=11;}
      else if(local.z<-.20){mech=3;serial=5+(local.x>0.?1:0)+(local.y>0.?2:0);}
      else {mech=5;serial=12;}
   }
   c=vec3(float(id),float(mech),float(serial))/255.;'''))
    path=stage/'stage/surface.frag';code=path.read_text()
    before='if(exportPass==1)c=vec3(5./255.);'
    assert code.count(before)==1
    path.write_text(code.replace(before,'''if(exportPass==1)c=vec3(5./255.,coverage*contact,coverage*soft);
 if(exportPass==3)c=reflection*(.17+.83*grounded);'''))
    state,ctx=production.init(samples=0)
    if old:
        state['pos'][scene.HIT:scene.HIT+480,3,2]+=np.loadtxt(scene.SILVER/'landing/dz.tsv',skiprows=1)[:,1]
        scene.delay_secondary_events(state['events'])
    else:
        from adapter import transform_world
        transform_world(scene,state)
    ctx.mist.draw=lambda *args:None
    ctx.record=False;ctx.has_bank=False
    return state,ctx,production.draw
def main():
    world,ctx,draw=configure()
    shape=(96,624,1344)
    ids,part,identity,ao=[np.memmap(tmp/(k+'.u8'),mode='w+',dtype='uint8',shape=shape) for k in ('ids','parts','identity','ao')]
    enc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-an','-threads','2','-c:v','libx264','-crf','12','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(dest/'reflection.mp4')],stdin=sp.PIPE)
    log=[]
    for j in range(96):
        i=scene.HIT+j*5
        ctx.prog['exportPass']=1;ctx.floor['exportPass']=1
        image=draw(world,ctx,i)
        z=np.frombuffer(ctx.render.read(components=1,attachment=-1,dtype='f4',alignment=1),'f4').reshape(624,1344)[::-1]
        image[z==1]=0
        blue,green,red=cv.split(image)
        assert red.max()<=12
        car=red==4
        ids[j]=red;part[j]=np.where(car,green,0);identity[j]=np.where(car,blue,0)
        ao[j]=np.where(red==5,.75*green+.25*blue,0).astype('uint8')
        assert part[j].max()<=5 and np.all(identity[j][car]<=12)
        ctx.prog['exportPass']=0;ctx.floor['exportPass']=3
        ref=draw(world,ctx,i)
        enc.stdin.write(cv.resize(ref,(1344,624)).tobytes())
        for k in range(1,13):
            ys,xs=np.where(identity[j]==k)
            log.append([j,i-scene.HIT,k,len(xs),round(xs.mean(),2) if len(xs) else '',round(ys.mean(),2) if len(xs) else ''])
        if j%24==0:print('index',j,np.bincount(identity[j].ravel(),minlength=13)[1:].tolist(),flush=True)
    enc.stdin.close();assert enc.wait()==0
    for k,arr in [('ids',ids),('parts',part),('identity',identity),('ao',ao)]:
        np.savez_compressed(dest/(k+'-24.npz'),**{k:arr})
    with (dest/'visibility.csv').open('w') as h:
        writer=csv.writer(h,lineterminator='\n');writer.writerow(['frame','tick','id','pixels','visible_cx','visible_cy']);writer.writerows(log)
if __name__=='__main__':main()

"""Check visibility before encoding. Verify all final 24 Hz decodes separately."""
import sys, json,hashlib
from pathlib import Path
import numpy as np,cv2 as cv
from review import O,E,slow,pair
from props import a,p,sparks
import dolly
def run(root):
    eye,r,tr,k=dolly.setup()
    np.savez_compressed(E/'dolly.npz',eye=eye,rotation=r,translation=tr,K=k)
    table=[]
    def read(version,tag,i):
        f=root/version/(tag+'-%03d.png'%i)
        x=cv.imread(str(f),-1);assert x.shape==(624,1344,4)
        return x
    def count(b):return int(np.count_nonzero((b[:,:,0]==1)&(b[:,:,1]==64)))
    for i in range(96):
        high=read('natural','natural',i);n=read('adjust','natural',i)
        l=read('relit','relit',i);s=read('support','support',i)
        assert np.array_equal(n,l),i
        mask=s[:,:,0]
        y,x=np.nonzero(mask==1);vb,ub=np.nonzero(mask==2)
        table.append(dict(frame=i,high=count(high),natural=count(n),support=count(s),
                          changed=int(np.count_nonzero(np.any(l!=s,axis=2))),
                          car_bounds=[int(x.min()),int(y.min()),int(x.max()),int(y.max())],
                          vault_right=int(ub.max()),gap=int(x.min()-ub.max())))
    d=np.genfromtxt(E/'clearance.csv',names=True,delimiter=',')
    assert len(d)==480
    q=sparks();idx=q[:,0].astype(int);corner=q[:,1].astype(int)
    assert np.all(p[idx,corner].force>500)
    coords=np.array([p[idx,corner].x,p[idx,corner].y,np.maximum(.005,p[idx,corner].z)]).T
    assert np.allclose(coords,q[:,3:6])
    contact=p.force.sum(1)
    old=json.loads((E/'nested-local.json').read_text())['rows']
    assert len(set(row[2]for row in old[84:]))==1
    pulses=(contact>0).astype(int)
    stat=dict(first_spark=int(idx.min()),spark_count=len(idx),
            no_contact_births=int((contact[idx]==0).sum()),old_samples=len(old[84:]),
            before_mm=round(float(d['min_z_before'].min()*1000),3),after_mm=round(float(d['min_z_after'].min()*1000),3),
            beacon_mm=round(float(d['lamp_min_z'].min()*1000),3),
            wheel_mm=round(float(d['wheel_clearance_needed'].max()*1000),3),
            yield_mm=round(float(d['max_right_yield'].max()*1000),3),
            load_on=np.where(np.diff(pulses,prepend=0)>0)[0].tolist(),
            load_off=np.where(np.diff(pulses,prepend=0)<0)[0].tolist(),
            speed_m_s=[float(a.vy[240]),float(a.vy[475])],travel=float(a.y[475]-a.y[240]),
            identical_grade_buffers=96,
            visible_change_frames=sum(row['changed']>0 for row in table),
            gap_min_post40=min(row['gap']for row in table[40:]),
            old_hidden=[row['frame']for row in table if row['support']==0])
    print(stat,flush=True);print([(j,table[j]['high'],table[j]['support'])for j in range(12,17)],flush=True)
    (E/'visibility-final.json').write_text(json.dumps(dict(summary=stat,views=table),indent=1)+'\n')
def daily():
    for title,names,labels in [
        ('material',['natural','relit','support'],['N　原始材质','E　分部件估计颜色和黑位','F　加入右侧受压、轮胎和警灯支架接地约束']),
        ('physical',['seam','locked','support'],['S　上一轮镜头，摄影观感参考','D　强约束 H3，注意底盘火光','F　三维部件直接成像，火星按接触发射'])]:
        pair(title,names,labels)
        (E/(title+'-audit.json')).write_text(json.dumps(slow(title),indent=1)+'\n')
if __name__=='__main__':
    run(Path(sys.argv[1]))
    daily()

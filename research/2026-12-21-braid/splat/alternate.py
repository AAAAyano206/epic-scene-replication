"""Render a secondary registered Helsinki location through the same 690 cameras."""
from corridor import *
root=Q/'quay';root.mkdir(parents=True,exist_ok=True)
out=root/'frames';out.mkdir(exist_ok=True)
cams=np.loadtxt(D/'evidence/camera.tsv')
start=time.monotonic()
offset=np.array([246.,580.,0.])
stats=[]
with sp.Popen([m.PROJECTOR,points],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL)as p:
 for i,row in enumerate(cams):
  rgba,z=render(p,row,offset)
  alpha=rgba[:,:,3]
  support=cv.GaussianBlur(alpha,(7,7),1.4)
  rgba=rgba[:,:,[2,1,0,3]].copy()
  rgba[:,:,3]=np.where(support>=5,alpha,0)
  valid=rgba[:,:,3]>3
  stats.append([i,valid.mean(),np.min(z[valid])if valid.any()else 650.])
  assert cv.imwrite(str(out/f'{i:04d}.png'),rgba,[cv.IMWRITE_PNG_COMPRESSION,2])
  assert cv.imwrite(str(out/f'{i:04d}.depth.png'),np.uint16(np.round(z*65535/650.)),[cv.IMWRITE_PNG_COMPRESSION,2])
  if not i%100:print(i,stats[-1],flush=True)
 p.stdin.close();assert p.wait()==0
table=np.asarray(stats)
np.savetxt(D/'evidence/quay.tsv',table,fmt=['%d','%.5f','%.4f'],delimiter='\t',header='frame\tcoverage\tminimum_depth_m')
report=dict(translation=offset.tolist(),render_s=time.monotonic()-start,frames=len(table),eligible_frames=int((table[:,1]>0).sum()),mean_coverage=table[:,1].mean(),minimum_depth_m=table[:,2].min(),points_sha256=m.sha256(points))
print(report)
(D/'evidence/quay.json').write_text(json.dumps(report,indent=1)+'\n')

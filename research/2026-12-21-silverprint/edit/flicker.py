"""Flag local appearance discontinuities. The same moving camera is required for comparison."""
from review import read,media,ev,root,cv2 as cv,np,sys,json
import csv

masks=np.load(root.parent/'2026-12-21-fourway/evidence/ids.npz')['ids']
# Sample sky/street, and the projected car area including the contour.
def test(k):
 last=None
 rows=[]
 flow=cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_FAST)
 flow.setUseSpatialPropagation(True)
 h,w=312,672
 x,y=np.meshgrid(np.arange(w,dtype='f'),np.arange(h,dtype='f'))
 zones=('street','police')
 for i,img in enumerate(read(media(k))):
  frame=cv.resize(img,(w,h),interpolation=cv.INTER_AREA)
  gray=cv.cvtColor(frame,cv.COLOR_BGR2GRAY)
  if last is not None:
   back=flow.calc(gray,last,None)
   ax,ay=x+back[:,:,0],y+back[:,:,1]
   forward=flow.calc(last,gray,None)
   consistency=cv.remap(forward,ax,ay,cv.INTER_LINEAR)+back
   ok=(np.sum(consistency**2,axis=2)<1.25**2)&(ax>=1)&(ax<w-2)&(ay>=1)&(ay<h-2)
   err=cv.absdiff(gray,cv.remap(last,ax,ay,cv.INTER_LINEAR))
   label=masks[i,1::2,1::2]
   row={'frame':i}
   for name,region in zip(zones,[(y<64)&(label==0),label==4]):
    active=region&ok
    assert active.any()
    row[name+'_valid']=float(active.sum()/region.sum())
    row[name+'_mae']=float(np.mean(err[active]))
    row[name+'_flow']=float(np.median(np.linalg.norm(back[active],axis=1)))
    row[name+'_luma']=float(gray[region].mean())
   rows.append(row)
  last=gray
 return rows
result={}
with (ev/'flicker.csv').open('w',newline='') as f:
 writer=None
 for k in sys.argv[1:]:
  rows=test(k)
  if writer is None:
   writer=csv.DictWriter(f,['sample',*rows[0]],lineterminator='\n')
   writer.writeheader()
  writer.writerows(dict(sample=k,**x)for x in rows)
  stats={}
  for region in ['street','police']:
   def arr(key):return np.array([x[region+'_'+key] for x in rows])
   e=arr('mae')
   l=np.abs(np.diff(arr('luma')))
   stats[region]={'mean_valid':round(arr('valid').mean(),4),'median_warp_error':round(np.median(e),3),'max_warp_error':round(e.max(),3),'worst_frame':int(e.argmax()+1),'max_mean_luma_step':round(l.max(),2),'step_frame':int(l.argmax()+2),'flow_first_half_px':round(np.median(arr('flow')[:47]),2)}
  result[k]=stats
  print(k,[(v['median_warp_error'],v['max_warp_error'],v['worst_frame'],v['max_mean_luma_step']) for v in stats.values()],flush=True)
(ev/'flicker.json').write_text(json.dumps(result,indent=2)+'\n')

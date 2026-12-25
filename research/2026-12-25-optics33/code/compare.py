"""Make unscaled side-by-side comparison panels. Pixel counts are diagnostics, not acceptance thresholds."""
from publish import *
tags=['r36','r36b','r36c','r36d','r36e','r36f','r36g','r36h']
def part(tag,i,x,y,w,h):
 im=read(tag,i);crop=im[y:y+h,x:x+w]
 assert crop.shape[:2]==(h,w)
 return crop
def assemble():
 stats={}
 for tag in tags:
  a=part(tag,6,1172,568,131,57);b=part(tag,5,670,787,580,97)
  stats[tag]={'over204_at_quarter_percent':round(100*float((a.mean(2)>204).mean()),3),'under16_at_rear_percent':round(100*float((b.mean(2)<16).mean()),3)}
 (base/'log/regions.json').write_text(json.dumps(stats,indent=1)+'\n')
 print(stats)
 sheet([label(part(t,6,944,487,451,199),t.upper()+'    270 deg   /   1:1')for t in tags],'pillar',2)
 sheet([label(part(t,i,x,y,w,h),t.upper()+'    1:1') for i,x,y,w,h in [(6,999,485,412,196),(6,1152,604,412,321),(2,1020,637,412,238),(5,749,708,412,212)]for t in ['r36','r36d']],'evolution',2)
 sheet([label(cv2.resize(read('r36d',i),(834,469),interpolation=cv2.INTER_AREA),'R36D     /     '+str(ang)+' deg') for i,ang in enumerate((0,38,90,142,180,270),1)],'six',2)
 sheet([label(cv2.resize(read('r36d',i),(800,450),interpolation=cv2.INTER_AREA),'R36D     /     '+str(ang)+' deg') for i,ang in [(7,318),(8,221)]],'street-pair',2)
 sheet([label(cv2.resize(read(t,i),(720,405),interpolation=cv2.INTER_AREA),t.upper()+'    /    '+str(i)) for i in (4,5) for t in ('r36h','r36i')],'projection',2)
 for i in range(1,7):
  rows=[json.loads((base/'frames'/t/f'{i:02}.json').read_text()) for t in ['r36h','r36i','r36j']]
  for key in ['cam_to_world','samples','width','height','applied_exposure_ev','sky','loads','drops_m']:
   assert rows[0][key]==rows[1][key]==rows[2][key]
  assert rows[0]['world_yaw']==rows[1]['world_yaw'] and rows[2]['world_yaw']==-4
 for i in range(1,9):
  meta=[json.loads((base/'frames'/('hold' if t=='r36' and i>6 else t)/f'{i:02}.json').read_text()) for t in tags[:-1]]
  for key in ['cam_to_world','angle','width','height','samples','world_yaw','sky','loads','drops_m']:
   assert all(r[key]==meta[0][key]for r in meta),(key,i)
 print('Camera, light map and wheel state match across all 8 views')
if __name__=='__main__':assemble()

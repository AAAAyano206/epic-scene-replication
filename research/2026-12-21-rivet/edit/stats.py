from build import *
import numpy as np
def stats():
 keys='quay chase bends viaduct funnel bridge r-quay r-chase r-bends r-viaduct r-funnel r-bridge impact join'.split()
 reports=[json.loads((Q/'logs'/f'{k}-print.json').read_text()) for k in keys]
 tests=[json.loads((Q/'logs'/f'{k}.json').read_text()) for k in ['probe','pilot','control']]
 chosen=[row for row in reports if row['name'] in ['r-quay','r-chase','r-bends','r-viaduct','join','impact','r-bridge']]
 def summarize(group):
  return dict(count=len(group),frames=sum(i['frames'] for i in group),scene_exposures=sum(i['scene_samples'] for i in group),render_s=round(sum(i['elapsed'] for i in group),3),post_s=round(sum(i.get('seconds',0) for i in group),3))
 a=np.loadtxt(E/'impact-motion.tsv');n,ok,err=a.sum(0)
 r=dict(tests=summarize(tests),all_reels=summarize(reports),finished=summarize(chosen),motion=dict(pairs=len(a),confident=int(n),within_four_px=float(ok/n),mean_px=err/n))
 print(r);(E/'cost.json').write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':stats()

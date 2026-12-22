"""Encode full frame and detail comparisons for the same 96 source frames."""
from pathlib import Path
import subprocess as sp,sys,importlib.util,json,cv2 as cv,numpy as np
from audit import names,D,P
spec=importlib.util.spec_from_file_location('screen',P/'screen.py')
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
def build(stage):
 out=s.out=D/stage/'outputs'; group=names[stage]
 caps=[cv.VideoCapture(str(out/(n+'.mp4'))) for n in group]
 assert all(c.isOpened() and c.get(7)==96 for c in caps)
 titles=(['A    G10 基线','B    仅左门记忆','C    仅车顶受力','D    左门与车顶联合控制'] if stage=='first' else
         ['A2    首轮联合复跑','B2    细化左门记忆','C2    细化车顶受力','D2    两项同时细化'])
 labels=[s.strip(840,title) for title in titles]
 bars=[s.strip(840,t) for t in (['A    基线  /  门皮与后柱','B    左门记忆  /  门皮与后柱','A    基线  /  车顶接触','C    车顶控制  /  车顶接触'] if stage=='first' else ['A2    联合复跑  /  门皮与后柱','B2    左门返工  /  门皮与后柱','A2    联合复跑  /  车顶接触','C2    车顶返工  /  车顶接触'])]
 movies=[s.encode(n,1680,876,fps) for n,fps in [('comparison',24),('detail-slow',6)]]
 for i in range(96):
  a=[c.read()[1] for c in caps]
  crops=[a[0][155:389,430:934],a[1][155:389,430:934],a[0][324:558,330:834],a[2][324:558,330:834]]
  for idx,(frames,banners) in enumerate(((a,labels),(crops,bars))):
   stageimg=np.zeros((876,1680,3),np.uint8)
   for j,frame in enumerate(frames):
    y=(j//2)*438;x=(j%2)*840
    stageimg[y:y+48,x:x+840]=banners[j]
    stageimg[y+48:y+438,x:x+840]=cv.resize(frame,(840,390),interpolation=cv.INTER_AREA if not idx else cv.INTER_CUBIC)
    cv.putText(stageimg,('H3   1x' if not idx else 'H3  .25x')+f'   F{i:02}',(x+618,y+32),0,.62,(191,226,89),1,cv.LINE_AA)
   movies[idx].stdin.write(stageimg.tobytes())
   if idx and i in [34,44]:cv.imwrite(str(out.parent/'evidence'/('detail-%02d.jpg'%i)),stageimg)
 for c in caps:c.release()
 for p in movies:s.finish(p)
 for n in group+['comparison']:
  sp.run(['ffmpeg','-v','error','-y','-i',str(out/(n+'.mp4')),'-an','-c:v','copy','-bsf:v','setts=pts=4*PTS:dts=4*DTS:duration=4*DURATION','-movflags','+faststart',str(out/(n+'-slow.mp4'))],check=True)
 html=(P/'review.html').read_text().replace('Prism','Stanchion '+stage)
 lines=html.splitlines()
 for i,line in enumerate(lines):
  if line.startswith('const sources='):lines[i]="const sources=[['comparison','四路对照 · 原速'],['comparison-slow','四路对照 · ¼ 速'],['detail-slow','左门和落顶对照 · ¼ 速']]"
  if line.startswith('for(const [id,title]'):lines[i]='for(const [id,title] of '+json.dumps(list(zip(group,titles)),ensure_ascii=False)+"){sources.push([id,title+' · 原速'],[id+'-slow',title+' · ¼ 速'])}"
  if "menu.value==='projection'" in line:lines[i]=line.split('=menu.value')[0]+'=n<17?'+line.split('n<17?')[-1]
 (out.parent/'review.html').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':build(sys.argv[1])

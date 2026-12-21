"""Review only frames decoded from the released streams and the direct H3 control."""
from picture import *
def readframes(source,ids):
 cp=cv.VideoCapture(str(source),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 n=int(cp.get(7));result={}
 for i in range(n):
  assert cp.grab()
  if i in ids:result[i]=cp.retrieve()[1]
 cp.release()
 assert len(result)==len(set(ids))
 return result
def label(im,text):
 pic=cv.resize(im,(430,200),interpolation=cv.INTER_AREA)
 for width,color in [(3,(7,7,7)),(1,(200,244,246))]:cv.putText(pic,text,(7,19),0,.46,color,width,cv.LINE_AA)
 return pic
def grid(name,row):
 cv.imwrite(str(E/(name+'.jpg')),np.vstack([np.hstack(k)for k in row]),[cv.IMWRITE_JPEG_QUALITY,95])
def main():
 ts=[0,72,90,124,155,177,215,264,350,555,689]
 sources=[REC/'outputs/impact-120.mp4',O/'impact-120.mp4',O/'side.mp4']
 streams=[readframes(s,ts)for s in sources]
 for k,ids in enumerate([ts[:6],ts[6:]]):
  grid('compare-'+str(k+1),[[label(m[i],f'{name}  {i}/120s') for m,name in zip(streams,['Recoil','Emulsion','Curb'])]for i in ids])
 v=D/'takes/transfer.mp4'
 idx=[0,12,17,24,31,34,43,46,60,84,108,132]
 cp=cv.VideoCapture(str(v));n=int(cp.get(7));cp.release()
 idx=[i for i in idx if i<n];idx.append(n-1)
 generated=readframes(v,idx)
 timings=[min(689,5*i) for i in idx]
 expected=readframes(sources[1],timings)
 for k in range(0,len(idx),7):
  grid('control-'+str(1+k//7),[[label(generated[i][72:696],f'H3  {i}/24s'),label(expected[min(689,i*5)],f'Solve  {i*5}/120s' if i*5<690 else 'End pose only, 689/120s')]for i in idx[k:k+7]])
 assert np.array_equal(np.loadtxt(E/'camera.tsv'),np.loadtxt(REC/'evidence/camera.tsv'))
 m=json.loads((E/'render.json').read_text());old=json.loads((REC/'evidence/render.json').read_text())
 assert m['world_sha256']==old['world_sha256']
 cut=readframes(O/'emulsion.mp4',[712,751,752,753,754,766,788,860,889,890,891,892])
 grid('cuts',[[label(cut[i],f'Film  {i}/24s')for i in row]for row in [[712,751,752],[753,754,766],[788,860,889],[890,891,892]]])
 print('camera+solver match')
if __name__=='__main__':main()

"""Directional edge check on the decoded master, by visible physical surface."""
from picture import *
from audit import tile,grid
def gradients(image):
 y=cv.cvtColor(image,cv.COLOR_BGR2GRAY)
 x,y=[cv.Sobel(y,cv.CV_32F,i,1-i,ksize=3)for i in [1,0]]
 return cv.magnitude(x,y),cv.phase(x,y,angleInDegrees=True)%180
def compare(key):
 masks=np.load(Q/'masks.npy',mmap_mode='r')
 def read(k):
  c=cv.VideoCapture(str(O/k),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
  assert c.get(7)==690
  return c
 src=read('guide-120.mp4');finished=read(key+'.mp4')
 out=[];tiles=[]
 labels=['yellow','blue','vault','police','police_near_road','vault_police_border']
 for i,(identity,depth,close)in enumerate(map(cv.split,masks)):
  ok,image=src.read();assert ok
  ok,pic=finished.read();assert ok
  mag,angles=gradients(image);dst,others=gradients(pic)
  # Compare the outer silhouette of each projected object. Within 3 full-size
  # pixels in each axis, look for a comparable gradient with aligned normal.
  def expand(m):return cv.dilate(m.astype('uint8'),np.ones((3,3),'uint8'))>0
  def border(k):return expand(identity==k)&expand(identity!=k)
  regions=[border(k)for k in [51,102,153,204]]
  regions.extend([regions[3]&expand((identity==204)&(close>100)),regions[3]&regions[2]])
  band=np.logical_or.reduce(regions)
  loc=cv.resize(band.astype('uint8'),(1344,624),interpolation=0)
  loc[:4]=0;loc[-4:]=0;loc[:,:4]=0;loc[:,-4:]=0
  y,x=np.nonzero((mag>104)&(loc>0))
  has=np.zeros(len(y),bool);angles=angles[y,x]
  for dy in range(-3,4):
   for dx in range(-3,4):
    dif=np.abs(angles-others[y+dy,x+dx])
    has|=(dst[y+dy,x+dx]>68)&((dif<=25)|(dif>=155))
  counts=[]
  for region in regions:
   sel=region[y//3,x//3]
   counts.extend([int(sel.sum()),int((sel&has).sum())])
  out.append([i]+counts)
  if i in [66,72,86,111,124,145,177,203,267,368,555,688]:
   col=pic.copy()
   col[y[~has],x[~has]]=[25,35,255]
   col[y[has],x[has]]=[30,220,95]
   tiles.append(tile(col,f'{key} / {i}'))
 grid(tiles,key+'-outline.jpg',3)
 np.savetxt(E/(key+'-outline.tsv'),out,fmt='%d',delimiter='\t',header='frame\t'+'\t'.join(k+'_'+j for k in labels for j in ['tested','near']))
 totals=np.array(out)[:,1:].reshape((690,6,2))
 report={}
 for k,z in zip(labels,totals.transpose(1,0,2)):
  tested,near=z.sum(0).tolist()
  report[k]=dict(tested=tested,near=near,rate=near/tested if tested else None,frames=int((z[:,0]>0).sum()))
 (E/(key+'-outline.json')).write_text(json.dumps(report,indent=1)+'\n')
 print(key,report)
if __name__=='__main__':
 for k in sys.argv[1:]:compare(k)

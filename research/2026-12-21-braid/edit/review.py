"""Check all film collision exposures against the native master and review each adjacent cut."""
from audit import *
def main():
 movie=O/'braid.mp4'
 data=meta(movie)
 assert data['sha256']==json.loads((D/'story/delivery.json').read_text())['sha256']
 stamp=sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','packet=pts','-of','csv=p=0',movie],text=True)
 pts=np.fromstring(stamp,sep=' ')
 assert len(pts)==7200 and (pts==np.arange(7200)*1000).all()
 film=capture(movie)
 start=5680+frame('hit')
 film.set(1,start)
 assert start==6433
 raw=cv.VideoCapture(str(O/'h3-120.mp4'),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
 series=[]
 for i in range(690):
  assert raw.grab()
  if i%5==0:
   a=film.read()[1];b=raw.retrieve()[1][18:-18]
   diff=cv.absdiff(a,b)
   series.append((start+i//5,i,diff.mean(),np.mean(diff>20)))
 assert len(series)==138 and max(x[2]for x in series)<4
 np.savetxt(E/'master-check.tsv',series,fmt=['%d','%d','%.5f','%.5f'],delimiter='\t',header='film_frame\tnative_frame\tmae\trate_above_20')
 tiles=[]
 for r in rows():
  for k in [r['start'],(r['start']+r['last'])//2,r['last']-1]:
   film.set(1,5680+k)
   tiles.append(tile(film.read()[1],f"{r['key']} / {(5680+k)/24:.3f}"))
 for j in range(3):grid(tiles[24*j:24*j+24],f'review-{j+1}.jpg',3)
 film.release();raw.release()
 (E/'delivery.json').write_text(json.dumps(dict(media=data,hit_first=start,hit_end_exclusive=start+138,decoded_references=len(series),max_mae=max(x[2]for x in series),pts_step=1000,timescale=24000),indent=2)+'\n')
 print('Verified',data['sha256'],max(x[2]for x in series))
if __name__=='__main__':main()

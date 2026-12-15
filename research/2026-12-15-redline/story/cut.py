"""Offline editing decisions in original camera frames. No holds, repeats or generated in-betweens."""
from pathlib import Path
import json
import sys
import board
root = board.root
names = {int(n.split('-')[0]): n for n, *_ in board.rows}
# Shot, first original frame, frames used, crop top, production sound channel or recorded alternative, crop width.
# Sound sources outside frame are sound bridges. The numbers are take indices, zero means use only beds/score.
reels=[
(46, [
(1, 7, 132, 64),(71, 11, 96, 84),(2, 2, 110, 64),(3, 78, 57, 96),
(73, 7, 106, 82),(4, 3, 124, 42),(8, 3, 105, 72),(5, 6, 101, 72),
(6, 13, 108, 40,2),(7, 7, 106, 12),(11, 14, 59, 92,11,1152)]),
(90, [
(9, 0, 19, 148,9,1152),(85, 28, 61, 86),(14, 4, 94, 88),(10, 6, 131, 76),(15, 4, 94, 96,19),
(16, 3, 104, 76),(13, 4, 104, 50),(17, 3, 121, 84),
(84, 4, 96, 50,14),(20, 3, 120, 88),(82, 10, 54, 86,14),(74, 9,58,70)]),
(141, [
(24, 15, 98, 104,10),(25, 5, 119, 76),(19, 4, 125, 74),(86, 3, 110, 70),
(26, 43, 94, 92),(27, 4, 130, 80),(28, 4, 64, 80),(87, 3, 88, 70),
(39, 5, 104, 76),(88, 4, 102, 72),(90,4,90,84),(30,6,100,78)]),
(185, [
(31, 5, 111, 78),(37, 7, 100, 52,31),(21, 18, 102, 72,2,1152),
(34, 9, 88, 92),(33, 13, 114, 84),(32, 2, 132, 46,31),
(35, 9, 90, 84),(36, 43, 96, 86),(38, 35, 104, 76),(40, 5, 119, 76)]),
(235,[
(42,4,119,78),(44,15,88,80,19,1152),(45,6,135,92),(46,0,48,80),
(47,4,140,80),(48,54,86,82),(50,7,124,80,14,1152),(51,5,129,82),
(52,4,116,106,19,1152),(53,5,139,82),(54,0,76,72)]),
(271,[
(55,4,84,78),(83,9,80,58,55),(57,6,75,80),(58,3,88,80),
(81,6,65,160,55,1088),(60,8,94,84),(79,8,48,80),(62,8,54,86),(61,5,81,82),
(64,5,74,70),(63,5,121,80)]),
(300,[
(65,8,86,50),(66,7,97,76),(72,35,89,54,68),(67,8,126,44,68),
(68,12,90,78),(69,7,108,40,68),(70,8,100,68)])]
def timeline(strict=True):
    edits=[]
    clock=0
    used=set()
    for target, rows in reels:
        for row in rows:
            k,start,n,top,*opts=row
            snd=opts[0] if opts else k
            width=opts[1] if len(opts)>1 else 1344
            assert not set(range(start,start+n)).intersection({f for i,f in used if i==k})
            used.update((k, f) for f in range(start,start+n))
            assert start+n<=144 and start>=0 and n>0 and top%2==0 and top+width*15//32<=768 and width%64==0
            edits.append(dict(take=names[k],number=k,first=start,frames=n,top=top,width=width,audio=names.get(snd),at=clock))
            clock+=n
        if clock!=24*target: print('Reel',target,'actual',clock,'change',target*24-clock)
        if strict: assert clock==24*target
    return edits
if __name__=='__main__':
    rows=timeline('--draft' not in sys.argv)
    if '--show' in sys.argv:
        for x in rows: print('%6.2f  %s'%(x['at']/24,x['take']))
    if '--draft' not in sys.argv: (root/'edit.json').write_text(json.dumps(rows,indent=2)+'\n')

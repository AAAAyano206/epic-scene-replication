"""Camera-frame decisions, timed to the 300 second second draft. Use no duplicate frames."""
from pathlib import Path
import json
here=Path(__file__).resolve().parent
repo=here.parents[1]
old=here.parent/'2026-12-15-redline'
board=json.loads((here.parent/'2026-12-15-continuity/shots.json').read_text())
sources={int(p.name[:2]):p for p in (old/'outputs/takes').glob('*.mp4')}
used=set()
rows=[]
at=0
def add(n,first,frames,y=70,w=1344,grade=None,flip=False,x=None):
    global at
    if isinstance(n,int):
        kind='v1'
        f=sources[n]
        if grade is None:grade=n
        if n in (42,47,86):
            kind='comp'
            f=here/'outputs/pass'/(f.stem+'-paint.mp4')
    elif n=='white':
        f=here/'outputs/pass/17-corner-white-stripe.mp4'
        kind='comp'
    else:
        f=here/'outputs/takes'/(n+'.mp4')
        kind='new'
    if x==None:x=(1344-w)//2
    if grade is None:grade=0
    key=17 if n=='white' else n
    ids={(key,i) for i in range(first,first+frames)}
    assert used.isdisjoint(ids),n
    used.update(ids)
    assert first>=0 and frames>0 and 0<=y<=768-w*15//32 and 0<=x<=1344-w and w%64==0 and not (x%2 or y%2),n
    match=[s['n'] for s in board if 24*s['start']<at+frames and 24*s['end']>at]
    rows.append(dict(take=f.stem,kind=kind,source=str(f.relative_to(repo)),at=at,first=first,frames=frames,top=y,left=x,width=w,grade=grade,flip=flip,board=match))
    at+=frames
def mark(t):
    assert at==t*24,(at,t*24,rows[-1]['take'])
add(1,9,120,64)
add(2,9,54,78)
add(4,7,42,48)
add(73,11,54,82)
add(5,8,78,68)
add('91-whisper',1,60,84)
add('reader',33,120,174,1088)
add(7,9,96,18)
add(6,16,96,44)
add('pair',2,96,88)
add(82,7,72,78)
add(8,5,96,74)
add(4,53,50,42,1216)
add(11,9,46,98)
add(14,1,51,88)
add(9,0,21,108,1152)
add(24,6,72,108)
mark(51)
add(20,46,38,82)
add(85,36,27,90)
add('pair',99,31,92,1216)
add('mirror',1,76)
add(84,4,44,52)
mark(60)
add(26,52,42,96,grade=26)
add(13,8,54,44)
mark(64)
add('white',0,144,42)
mark(70)
add('junction-b',22,72,40)
add('climb',1,99,44)
add(13,65,69,60,1216)
add(15,4,44,84)
add('lamps',9,124,82)
mark(87)
add(90,6,44,68)
add(24,79,52,108,1216)
add(25,4,120,76)
add(82,81,42,80,1216)
add(18,4,54,52)
mark(100)
add(15,51,68,84,1216)
add(19,25,96,76)
add('bypass',0,54,70)
add('caught',0,17,82)
add('gate-back',23,125,52,1152,x=130)
add('bypass',54,96,70)
mark(119)
add(39,6,78,76)
add(88,12,50,74)
add(86,37,64,76,grade=35)
add(30,31,61,76)
add('reach',12,35,112,1152,grade=31)
add(32,3,65,52)
add(34,18,31,80)
add('wave',1,72,406,704,grade=31,x=290)
add(32,68,73,46,1216)
add(34,55,47,70,1216)
add(33,12,96,80)
add('wave',74,48,426,640,grade=31,x=298)
add('96-window',5,48,42,grade=32)
add(37,14,96,46)
add('96-window',54,96,80,1216,grade=32)
mark(159)
add(31,8,120,76,flip=True)
add(35,10,44,86)
add(36,26,44,76,flip=True)
add('89-sparks',15,32,78,grade=31)
add(36,73,65,76,flip=True)
add(38,41,66,72)
add(29,1,61,68,grade=38)
mark(177)
add(28,4,93,80)
add(84,50,53,60,1216)
add(40,6,106,76)
add(42,0,108,78)
add(44,13,48,70,1216)
add(45,2,96,96)
mark(198)
add(46,0,57,80)
add(47,3,39,80)
add(47,42,96,80)
add(48,51,48,78)
add(50,6,24,68)
add(51,9,40,72)
add(52,9,43,110)
add(50,31,37,64,1216)
mark(214)
add(55,0,57,72)
add(53,6,39,80)
add(53,45,96,80)
mark(222)
add(54,3,72,62)
add(55,61,55,74)
add(57,7,65,80)
add(83,17,96,106,1024,x=92)
add(58,2,70,72)
add(81,2,26,382,768)
add(58,72,66,84,1216)
add(81,29,68,402,768)
add('clear',4,130,72,grade=58)
add(60,8,96,126)
mark(253)
add(61,9,96,76)
add(64,3,96,68)
add(62,11,34,82)
add(63,0,38,72)
add(63,38,72,72)
add(11,78,24,146,1152,grade=62)
add(21,39,96,240,704,grade=72)
add(65,5,96,58)
add(66,11,96,82)
add(72,29,96,54)
add(67,8,96,52)
add('80-bow',4,48,80,grade=68)
add(68,2,48,78)
add(69,6,96,46)
add(70,4,96,66)
mark(300)
# Combine contiguous portions of the same take where camera geometry stays constant.
edl=[]
for c in rows:
    if edl and all(c[k]==edl[-1][k] for k in ('source','top','width','left','grade','flip')) and c['first']==edl[-1]['first']+edl[-1]['frames']:
        edl[-1]['frames']+=c['frames']
        edl[-1]['board']=sorted(set(edl[-1]['board']+c['board']))
    else:edl.append(c)
(here/'edit.json').write_text(json.dumps(edl,indent=2,ensure_ascii=False)+'\n')
print('cuts',len(edl),'needed',sorted(set(c['take'] for c in edl if not (repo/c['source']).exists())))

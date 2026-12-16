"""Conform the original five-minute film from retained source frames, with a new mix."""
from pathlib import Path
import argparse,os,sys,json
here=Path(__file__).resolve().parent
root=here.parents[1]; prev=here.parent/'2026-12-16-pickup'
runtime=root/'.runtime/rail/cache'
sys.path.insert(0,str(here.parent/'2026-12-15-recast'))
import assemble as a
f=a.f
def read(path):return json.loads(path.read_text())
def save(path,x):path.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
old=read(prev/'edit.json')
def at(i):return old[i-1]['at'] if i<=len(old) else 7200
def original(i,start,length,reason,**kw):
 return dict(old[i-1],first=start,frames=length,count=length,beat=reason)|kw
def new(name,start,length,reason,grade=0,top=68):
 w,h,y=(1920,900,60) if name=='signal' else (1344,630,top)
 return dict(source=str((here/'outputs'/(name+'.mp4')).relative_to(root)),take=name,kind='vii',at=0,first=start,count=length,frames=length,width=w,height=h,top=y,left=0,grade=grade,flip=False,beat=reason)
groups={}
def splice(i,j,*rows):
 assert at(j+1)-at(i)==sum(a['frames'] for a in rows),(i,j,at(j+1)-at(i),sum(a['frames'] for a in rows))
 assert not any((k in groups) for k in range(i,j+1))
 groups[i]=list(rows)
 for k in range(i+1,j+1):groups[k]=[]
# Show only the approach on the warehouse bend. The later pass has one outcome.
splice(36,36,original(36,0,57,'白条接近，切在超车之前'))
# 2935 = 122.292 s. Frame 81 of the wide take covers the path of the coupe.
splice(56,61,
 original(56,4,20,'蓝车听见警告'),original(57,62,27,'黄车提醒'),
 new('signal',0,36,'道口红灯。单目深度反投影高斯与 DLSS 实渲'),
 new('rail-b',20,118,'同一高位宽镜内，蓝尾先离轨，车头占道，黑车留下',0,40),
 original(61,34,59,'追兵视点，货车封路'))
# Never return to the open-looking interior.
splice(66,66,new('cab-c',0,54,'车顶内衬、门框和驾驶座同框，开始听第二轨',32,28))
splice(73,73,new('cab-c',55,81,'红车听到篡改口供的指令',32,28))
# The driver's warning and lead-in are followed by contact and a tunnel exit.
splice(79,85,
 original(79,59,35,'灰车司机盯住前方'),original(80,0,65,'前跟两车接近，收窄空隙'),
 new('shear',0,55,'出口侧方剐擦，红车镜壳折回，灰车落后',35),
 original(84,110,34,'红车驶离隧道，尾翼和尾灯仍在'),
 new('cab-b',54,58,'出洞之后，红车驾驶员收稳方向盘',32,32),
 new('shear',79,52,'灰车落后，红车左门保留擦痕',35),
 original(85,0,99,'施工护栏挡住右侧，白条回到黄车侧面'))
splice(87,88,original(87,89,44,'回到黄车与追兵，保持原速'),original(88,52,54,'蓝车带着横向速度过弯，保持原速'))
splice(91,93,
 original(92,48,37,'黄车察觉左侧来车'),
 new('wedge',0,95,'白条与黄车被导流锥挤在同一通道，黄车修正方向'))
splice(94,94,original(94,72,72,'蓝车横向掠过，双灯车露出前轮'))
splice(95,100,original(95,12,20,'车头撞上分隔带'),
 original(96,0,49,'黑车侧翻，轮胎离地'),
 original(97,132,21,'蓝车驾驶员望向侧方'),
 original(96,74,42,'玻璃裂开，车体砸地'),
 original(99,3,94,'车底与路面，余波保持原速'))
splice(113,114,original(113,36,71,'蓝黄两车把灰车留在主路方向'))
splice(115,117,new('split',0,94,'灰左红右，水泥墩把两条路隔开',203,136),
 original(117,104,54,'灰车继续走主路，才报告错过出口'))
splice(121,124,original(122,2,33,'渡轮码头近岸'),
 new('arrival',0,133,'后跟红车沿码头直线驶入，刹车灯亮',203,100),
 original(124,81,53,'看见白外套，准备停车'))
# A camera is present before the archival audio plays. Cut on the microphone movement.
splice(131,131,new('tv-b',0,44,'摄影师、机身、采访对象和记者同框，先听旧录音',68,25))
splice(133,133,original(133,4,87,'记者陈述通话被隐瞒'))
splice(134,134,new('tv-b',48,66,'话筒转交女儿，第二轨指令公开',68,32))
def prepare():
 rows=[];clock=0
 for i,r in enumerate(old,1):
  for item in groups.get(i,[r]):
   row=dict(item,at=clock)
   rows.append(row);clock+=row['frames']
 assert clock==7200
 save(here/'edit.json',rows)
 f.load_edit(here/'edit.json')
 print(len(rows),'cuts',clock,'frames')
 return rows
def build():
 cache=runtime/'shots';cache.mkdir(parents=True,exist_ok=True)
 for p in (root/'.runtime/pickup/shots').glob('*.mp4'):
  dst=cache/p.name
  if not dst.exists() and '.tmp.' not in p.name:os.link(p,dst)
 gfx=root/'.runtime/recast/gfx'
 assert len(f.gfx_inventory(gfx))==1020
 f.HERE=here;f.OUTPUTS=here/'outputs';f.LOGS=here/'logs';f.RUNTIME=runtime
 f.build(argparse.Namespace(edit=here/'edit.json',dialogue=here/'sound/captions.tsv',gfx=gfx,audio=here/'sound/outputs/mix.wav',runtime=runtime,partial=None))
 for s in ('','-screen'):
  (f.OUTPUTS/('second-track'+s+'.mp4')).replace(f.OUTPUTS/('rail'+s+'.mp4'))
if __name__=='__main__':
 prepare()
 if '--render' in sys.argv:build()

"""Rebuild the 300 s film against the old 139 timing slots, preserving the earlier picture master."""
import csv,json,collections,subprocess as sp
from pathlib import Path
b=Path(__file__).resolve().parent;repo=b.parents[1]
old=b.parent/'2026-12-15-blackbox'
a=json.loads((old/'edit.json').read_text())
def end(k):return a[k-1]['at']+a[k-1]['frames']
def replace(i,src,first,count,why,box=None,g=None,stop=None,flip=None):
 r=a[i-1]
 oldend=end(i)
 if isinstance(src,int):
  z=a[src-1].copy()
  z.pop('beat',None)
 else:
  path=(b/'outputs/takes'/(src+'.mp4')) if not src.startswith('fix-') else b/'impact/outputs'/(src[4:]+'.mp4')
  z=dict(take=src,kind='recast',source=str(path.relative_to(repo)),left=0,top=68,width=1344,grade=0,flip=False)
 z.update(first=first,count=count,beat=why,at=r['at'],frames=r['frames'])
 if box is not None:
  x,y,w=box;z.update(left=x,top=y,width=w,height=w*15//32)
 if g!=None:z['grade']=g
 if flip!=None:z['flip']=flip
 a[i-1]=z
def keep(i,first,count,why,box=None,g=None):replace(i,i,first,count,why,box,g)
def split(i,at):
 t=round(at*24); e=end(i+1)
 a[i-1]['frames']=t-a[i-1]['at']
 a[i]['at']=t;a[i]['frames']=e-t
# Three manifestations of one prop. The terminal contact side only appears on the palm.
replace(14,21,0,27,'同一张蓝卡，触点朝上',box=(302,210,736))
keep(21,27,58,'她向同伴展示蓝卡，拢起五指')
replace(49,21,86,56,'回想手指合拢的瞬间，避免旧读卡器和另一张卡',g=72)
keep(18,29,68,'手指按住耳机，停车场里两列车。留到隧道再揭晓主管正脸',box=(0,182,576))
replace(28,30,0,56,'用红黄车外景承接第一道命令',g=90)
keep(30,59,64,'两车并行驶出港区')
replace(33,'night',0,81,'夜路侧跟，接双车起跑，去掉白天素材',g=0)
replace(34,'night',81,46,'前轮、水雾与车窗反光，蓝车画外提醒',box=(428,247,896),g=0)
keep(35,0,55,'后视镜出现黑车，保持黎明前的光线',g=90)
keep(36,27,101,'弯道拉开距离',g=90)
keep(47,15,77,'下层匝道，提前切掉亮天',g=201)
split(49,100.875)
replace(50,51,0,61,'他发现调包，车头从车库弯道冲出来，留到隧道才见正脸')
keep(51,61,83,'灰车离开地库，准备截击红车')
split(54,113.0)
replace(54,89,41,35,'与后段同一驾驶员、橙领蓝外套，车窗背景压暗',box=(451,156,832),g=90)
keep(55,14,102,'蓝车在前，双灯在后',g=34)
# The crossing is now a single action, followed by the black SUV braking.
keep(58,0,99,'蓝车不停驶过道口，火车已经在背景中')
replace(59,58,99,53,'长焦确认蓝车车尾已过道口，保留车外声',box=(140,190,1088))
keep(62,49,60,'镜头留在道口另一边急驶的蓝车',g=34)
keep(63,2,85,'黄车仍被追击，港口天光',g=202)
replace(64,63,87,55,'无线电跨越切镜，避免蓝车退回深夜',box=(200,152,992),g=202)
# Archive versus present: headset only for the infield, stable profile for the pursuit.
keep(71,0,42,'当年维修席耳机和话筒，避开正面容貌',box=(216,52,736),g=72)
keep(72,0,60,'今天的同一个声音，侧面确定驾驶席')
keep(77,0,45,'隧道侧后逼近')
keep(79,62,44,'近景司机加速')
keep(80,0,69,'两车逼近，仍有间隙')
keep(81,2,62,'险些擦到，收紧空间')
replace(82,80,70,73,'切回轮间距，掠过，无伤也无火星',box=(175,154,1024))
keep(83,74,67,'两辆车分开，继续行驶')
# Front hit at 201.0 s. Use the actual escape, cut the fake flare. A single new wreck.
keep(89,1,40,'蓝车驾驶员提前看见黄车',box=(335,134,896),g=202)
keep(94,0,143,'蓝车切出，后车压向隔离墩')
replace(95,'fix-hit',15,19,'引擎盖白条随车体运动，亮爆前切出',g=46)
replace(96,'fix-roll',1,47,'贴墩侧翻，车顶白条仍可辨',g=47)
keep(97,135,22,'蓝车反应，跨过撞击跳帧',box=(384,138,896),g=202)
replace(98,'fix-roll',83,38,'压暗轮圈和过亮底盘',g=48)
replace(99,'wreck',0,25,'车辆倒扣，护栏保持在右侧',g=202,flip=True)
replace(100,'wreck',66,91,'越过侧面糊变，切到雨水里的散落玻璃和残骸底边',box=(96,176,1152),g=202,flip=True)
split(95,201.0);split(94,200.25);split(96,202.92);split(97,203.8);split(98,205.33);split(99,206.33)
replace(102,56,111,46,'选无人追赶的蓝车后视镜头，排除撞毁的追兵重新出现',g=0)
keep(103,76,58,'蓝车回应求救，避开衣领',box=(337,119,896),g=202)
# Two cars enter the bridge at dawn. Show the same 911 from behind through the fork.
replace(108,'chase',1,77,'主桥上灰车追近，红车在前',g=203)
replace(109,'chase',78,76,'同一机位向外移，完整取代室内盘道',g=203)
replace(112,'wing',1,73,'蓝黄并行，保持保时捷贯穿尾灯',g=203)
replace(113,114,0,41,'灰车受到黄车牵制，避开另一款蓝车和驾驶员正脸',box=(440,195,896),g=203)
replace(114,114,42,84,'只取中间和右车，左侧留在反打交代',box=(457,218,864),g=203)
replace(115,'split',0,47,'实拍式后跟，红车在出口一侧，灰车在主道',g=203)
replace(116,'split',47,50,'红车退出画面右侧，跟拍灰车',g=203)
replace(117,'split',97,61,'灰车独自留在主桥，听见错过出口',g=203)
replace(118,112,74,82,'蓝黄车在主桥继续前进，不再漂移掉头',g=203)
orig=json.loads((old/'edit.json').read_text())
a[118]=dict(orig[116],at=a[118]['at'],frames=a[118]['frames'],first=84,count=67,grade=203,beat='两车离开，灰车在主桥中央逐渐落远',left=164,top=112,width=1024,height=480)
split(114,239.97);split(115,241.80);split(116,243.79);split(117,246.12);split(118,249.2)
# Dock. Avoid giving a false view of the rim morph.
keep(121,0,28,'红车独自驶向渡轮',g=203)
keep(123,62,74,'红车走港区支线',g=203)
replace(125,'brakes',0,95,'从车后看尾灯由暗转亮，不切换车身和轮圈',g=203)
replace(126,125,95,47,'切刹车灯，避开上方轮廓拖影，再切到她下车',box=(265,335,768),g=203)
split(125,266.71)
keep(128,0,71,'同一张深蓝卡交到记者手上，背面朝上')
split(127,270.29)
def write():
 clock=0;used=collections.defaultdict(set);report=[]
 with (b/'timeline.md').open('w') as w:
  print('# 第五版锁片表\n\n时间单位为秒。源片入帧从零起算，出点不计。\n\n|镜号|成片入点–出点|底片|起帧＋范围|处理|\n|---|---|---|---|---|',file=w)
  for i,r in enumerate(a,1):
   k=r['count'];n=r['frames'];m=r['first']
   assert clock==r['at'] and k>=n>0,(i,k,n)
   ids=set(range(m,m+k)); t=r['source']
   assert (repo/t).exists() and max(ids)<(144 if r['kind'] in ['v1','debris'] or r['take'].startswith('fix-') else 158),(i,t,m+k)
   assert not ids&used[t],(i,t,'overlap')
   used[t]|=ids
   assert 0<=r['left']<=1344-r['width'] and 0<=r['top']<=768-r.get('height',r['width']*15//32),i
   print(f"|{i}|{clock/24:.3f}–{(clock+n)/24:.3f}|{r['take']}|{m}＋{k}|{r.get('beat','')}|",file=w)
   if r!=orig[i-1]:report.append(i)
   clock+=n
 assert clock==7200
 (b/'edit.json').write_text(json.dumps(a,ensure_ascii=False,indent=2)+'\n')
 print(clock,len(a),len(report),'changed',report)
if __name__=='__main__':write()

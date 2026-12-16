"""Second pass after the independent screening. Retain the first export unchanged."""
import cut as c
from pathlib import Path
import argparse,json,os,sys,shutil,subprocess as sp
from cut import f,here,runtime,root,original,new,read,save
d=here/'outputs';logs=here/'logs'
def plan():
 rows=read(here/'edit.json')
 def replace(start,end,*parts):
  nonlocal rows
  assert sum(v['frames'] for v in parts)==end-start,(start,end,sum(v['frames'] for v in parts))
  ids={row['at']:i for i,row in enumerate(rows)}
  offset=start
  for part in parts:part['at']=offset;offset+=part['frames']
  rows[ids[start]:ids[end]]=parts
 # Hold one crossing in a single geography; go straight to the escaping car.
 replace(2874,3107,new('rail-b',20,138,'蓝车驶出交会区，机车进入，黑车留下',0,40),
         original(62,20,95,'蓝车重新驶入港区'))
 for i,row in enumerate(rows):
  if row['take']=='cab-c':
   rows[i]=dict(new('tunnel',row['first'],row['frames'],'硬顶内收听第二轨，侧窗墙体横向掠过',32),at=row['at'],width=1184,height=555,top=102,left=58)
 # Cut on the contact, before the headlamp on the other car changes colour.
 # The later detail excludes the grey headlight and retains the scrape on the door.
 replace(4064,4263,new('shear',0,25,'灰车压近，红车镜壳折回',35),
  new('cab-b',50,54,'红车驾驶员稳住方向盘',32,32),
  dict(new('shear',31,42,'折回的左外镜和门板',35),width=576,height=270,left=768,top=207),
  original(84,123,21,'红车已在室外'),
  original(85,0,57,'施工道，两车并行'))
 # No repeated truck approach or cones flying ahead of contact.
 replace(4263,4362,original(85,57,87,'车道逐渐变窄'),original(86,0,12,'黄车察看左侧'))
 replace(4362,4410,original(86,12,48,'右侧无路'))
 replace(4602,4734,original(92,60,39,'黄车望向追兵'),
  new('wedge',0,65,'白条逼近黄车，收在锥桶飞起之前'),
  original(89,43,28,'蓝车发现前面有险情'))
 # Preserve the whole onset and rotation at source rate. No reaction hiding the roll.
 replace(4806,5032,original(95,14,18,'黑车撞到隔离带'),
  original(96,0,144,'轮胎离地到车身翻转，保持一个连续机位'),
  original(99,2,64,'侧窗落地后的残骸，不跟拍大块玻璃'))
 replace(5759,5907,new('split',0,148,'分隔墩始终在场，红车右转，灰车沿左侧主路继续',203,136))
 replace(6839,6905,original(134,59,66,'三人背对镜头听主管命令，不把男性声音配给女儿'))
 return rows
def render():
 rows=plan();edit=here/'revision.json';save(edit,rows);f.load_edit(edit)
 u=runtime/'revision';u.mkdir(exist_ok=True)
 cache=u/'shots';cache.mkdir(exist_ok=True)
 gfx=root/'.runtime/recast/gfx'
 old=read(here/'edit.json');meta=read(logs/'finish.json')
 mapping={json.dumps(v,sort_keys=True):item for v,item in zip(old,meta['shots'])}
 for i,row in enumerate(rows,1):
  item=mapping.get(json.dumps(row,sort_keys=True))
  if not item:continue
  src=runtime/'shots'/item['file']
  dst=cache/(f'{i:03d}-'+src.name.split('-',1)[1])
  if src.exists() and not dst.exists():os.link(src,dst)
 f.HERE=here; f.OUTPUTS=u; f.LOGS=u; f.RUNTIME=u
 f.build(argparse.Namespace(edit=edit,dialogue=here/'sound/captions.tsv',gfx=gfx,audio=here/'sound/outputs/mix.wav',runtime=u,partial=None))
 for ext in ('','-screen'):
  (u/('second-track'+ext+'.mp4')).replace(d/('revision'+ext+'.mp4'))
 (u/'finish.json').replace(logs/'revision.json')
if __name__=='__main__':render()

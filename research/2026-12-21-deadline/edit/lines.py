from pathlib import Path
import csv
D=Path(__file__).resolve().parents[1]
voices={'patrol':('Dylan','中年男警察，低沉沙哑，贴着对讲机小声说，普通话。'),'command':('Ryan','男指挥官，沉着威严，男低音，标准普通话，短促干脆，压低音量。'),'driver':('Vivian','成熟女司机，克制沉稳，偏低女声，说普通话，吐字快，像在跟搭档说悄悄话。'),'partner':('Aiden','年轻男车手，普通话，喉音微哑，有些喘，语速偏快。')}
takes=[
('patrol','东口，截住一辆白货车。','平淡汇报，语气自然。'),
('command','把后门打开，查一下。','例行公事，句尾下沉。'),
('partner','他们要搜车了。','压低声音，有点焦急。'),
('driver','看我的。','冷静，胸有成竹，一口气说完。'),
('patrol','等一下！两辆皮卡，拖着金库！','突然打断，语速加快，压住音量。'),
('command','货车放行。全队追金库！','语气果断，清晰有力。'),
('partner','路中间有隔离带！','紧张急促，语速快。'),
('driver','你走右边，我走左边！','短促利落，斩钉截铁。'),
('partner','白车出去了。','松一口气，有些喘。'),
('driver','上桥就松索。','语速稍快，冷静下令。'),
('driver','现在！','果断，短促发力。'),
('patrol','报告，找到金库了。','停顿，带一点喘气。'),
('patrol','里面是空的。','愣了一秒，很轻，难以置信，压着嗓音。'),
('command','东口，那辆白货车呢？','幡然醒悟，压住怒气，最后三个字咬重。'),
('patrol','你让我放走了。','声音压低，语气迟疑，意识到不对劲。'),
('command','东口，放行。去追那两辆皮卡！','果断，语气硬，指令简短。')]
with (D/'radio/lines.tsv').open('w')as f:
 w=csv.writer(f,quoting=csv.QUOTE_ALL,delimiter='\t',lineterminator='\n')
 w.writerow(['id','speaker','spoken','direction','role','reuse'])
 for i,(role,line,extra) in enumerate(takes,1):
  who,tone=voices[role];w.writerow([f'r{i:02}',who,line,tone+extra+'不要朗诵，不要播音腔。',role,''])
alts=[
 ('command','白车放行。拦住那两辆皮卡。'),
 ('command','东口，刚才那辆货车呢？'),
 ('partner','他们要开后门了。'),
 ('partner','前面有隔离带。'),
 ('partner','咱们的车过去了。'),
 ('driver','上了桥，就把索松了。'),
 ('driver','松！'),
 ('patrol','队长，您刚让他走的。'),
 ('patrol','队长，里头什么都没有。'),
 ('patrol','等会儿，金库在那两辆皮卡后头。'),
 ('driver','你从右边过，左边归我。'),
 ('driver','我来引开他们。')]
with (D/'radio/pickups.tsv').open('w')as f:
 w=csv.writer(f,quoting=csv.QUOTE_ALL,delimiter='\t',lineterminator='\n');w.writerow(['id','speaker','spoken','direction','role','reuse'])
 for i,(role,line) in enumerate(alts,17):
  who,tone=voices[role]
  if role=='partner':who='Eric'
  w.writerow([f'r{i:02}',who,line,'近距离的普通话低声短句，自然、克制、语速正常。成年人的声音，音量小而清晰，平实严肃的电影对白，禁止夸张和喊叫。',role,''])

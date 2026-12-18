"""Port radio. Cue times are on the 300 s master, with the short cut starting at 215 s."""
from pathlib import Path
import csv
D=Path(__file__).resolve().parent
cast={
 'yellow':('Vivian','成年女司机，偏低的普通话女中音，咬字短，压着气说。声音靠得很近，急但不提高调门。'),
 'blue':('Dylan','成年男司机，偏低沉的年轻男中音，普通话，短促自然，干声，压住情绪。'),
 'dispatch':('Uncle_Fu','中年男警官，无线电里说话，沉稳简短、咬字清晰，语气平直，冷静地报位置。')}
lines=[
 (3.20,'yellow','听得见吗？','耳机有点杂音，小声确认。'),
 (10.42,'blue','两根索都挂住了。','动作熟练，尾字轻收。'),
 (18.56,'yellow','前面那两个红灯，过了就是外港。','边开车边说，语速稍快，重音在外港。'),
 (32.10,'dispatch','两辆皮卡，拖着个金库。封住正门。','先报情况，停顿一下再下令。'),
 (44.6,'blue','门口有人。','低声，注意力在前方。'),
 (55.4,'yellow','走运河边。','果断。'),
 (76.40,'dispatch','离那两根索远点。','压低的警告。'),
 (96.56,'blue','桥底下，右转。','快速报方向。'),
 (117.36,'yellow','他们在关门。','有一点急，尾音截住。'),
 (128.08,'blue','下坡，穿市场。','平静，简短。'),
 (143.2,'yellow','你那边怎么样？','担心，压着声音。'),
 (151.06,'blue','蹭了一下。能开。','短吸气，尽力不让她担心。'),
 (170.48,'dispatch','把市场那头也封上。','简短命令。'),
 (184.5,'yellow','左边有条检修道。','声音低，刚发现一条路。'),
 (198.70,'blue','那儿只够过一辆车。','明白对方的打算，平静，短句。'),
 (210.62,'yellow','我知道。','气息很轻，已经打定主意。'),
 (223.30,'yellow','右边来车了。','短促警告，别喊叫。'),
 (239.15,'yellow','松开你的索。','认真，沉下声。'),
 (242.95,'yellow','你先走。','说得很轻，克制，低声请求。'),
 (256.40,'dispatch','两头堵住。','无线电调度，简短。'),
 (276.36,'blue','我还在。','声音低而近，松了半口气，像只说给对方听，最后一个字放轻。'),
 (290.0,'yellow','听见了。','呼出一口气，几乎耳语。')]
with (D/'lines.tsv').open('w',newline='') as f:
    w=csv.writer(f,delimiter='\t',quoting=csv.QUOTE_ALL,lineterminator='\n')
    w.writerow(['id','speaker','spoken','direction','start','role','reuse'])
    for i,(t,who,words,direction) in enumerate(lines,1):
        voice,tone=cast[who]
        w.writerow([f'r{i:02d}',voice,words,tone+'真实的电影对白，别用播音腔，不笑演，不夸张。'+direction,t,who,''])

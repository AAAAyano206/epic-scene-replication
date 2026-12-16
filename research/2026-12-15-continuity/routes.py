"""Draw four schematic overhead shooting boards. Coordinates denote order, not scale."""
from pathlib import Path
D=Path(__file__).resolve().parent/'maps'
D.mkdir(exist_ok=True)
def line(x,y,x2,y2,col='#708593',w=2,other=''):
    return f'<path d="M{x} {y}L{x2} {y2}" stroke="{col}" stroke-width="{w}" {other}/>'
def label(x,y,t,size=22,c='#f8f6ef',weight=500):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{c}">{t}</text>'
def car(k,x,y,a=0):
    c=dict(R='#fa5348',B='#8ad6ff',Y='#ffce33',G='#9b9fac',A='#131a23',D='#131a23')[k]
    tag=dict(R='红',B='蓝',Y='黄',G='灰',A='甲',D='乙')[k]
    box=k in 'AD'
    wheels=''.join(f'<rect x="{u}" y="{v}" width="20" height="8" rx="2.5" fill="#03070b"/>' for u in [-39,19] for v in [-26,18])
    body=('<rect x="-51" y="-22" width="102" height="44" rx="6"/>' if box else '<path d="M-50 -16Q-49 -23 -35 -22L8 -21Q46 -23 51 -9L51 9Q46 23 8 21L-35 22Q-49 23 -50 16Z"/>')
    roof = '<path d="M-32 -16L-21 -19L14 -19L29 -14V14L14 19H-21L-32 16Z" fill="#12212b"/><path d="M-21 -15H11L17 -11V11L11 15H-21Z" fill="'+c+'"/>'
    if k=='A': roof+='<rect x="-49" y="-5" width="63" height="10" fill="#ffffff"/><rect x="30" y="-5" width="19" height="10" fill="#fff"/>'
    if k=='D':
        for t in (-14,14):roof+=f'<circle cx="49" cy="{t}" r="6" fill="#ffaf31"/><rect x="-52" y="{t-4}" width="7" height="8" fill="#ffaf31"/>'
    if k=='R':roof+='<rect x="-48" y="-24" width="7" height="48" fill="#b9222c" stroke="#ff7260"/>'
    return f'<g transform="translate({x} {y}) rotate({a})">{wheels}<g fill="{c}" stroke="#c7d4db" stroke-width="1.6">{body}</g>{roof}<path d="M40 -6L46 0L40 6" fill="none" stroke="{"#fff" if box else "#14232f"}" stroke-width="2"/></g>'+label(x-9,y-32,tag,19,'#ffbb52' if k=='D' else '#fff' if box else c,700)
def surface(y,mode):
    st=f'<rect x="412" y="{y-103}" width="1020" height="202" rx="13" fill="#263642"/>'
    for off in [-35,35]:st+=line(418,y+off,1423,y+off,'#50626d',2,'stroke-dasharray="20 17"')
    if mode=='split':
        for off in (-35,35):st+=line(885,y+off,1430,y+off,'#b4c3c8',5)
        for off,t in [(-64,'外环'),(3,'隧道'),(70,'货场')]:st+=label(1345,y+off+7,t,24,'#fbce83')
    if mode=='rail':
        st+=line(780,y,1426,y,'#c2cbd2',5)
        st+=line(1250,y+5,1250,y+92,'#fd6558',8,'stroke-dasharray="10 4"')+label(1286,y+60,'道口',23)
        st+=label(1286,y-35,'下穿',23)
    if mode=='works':
        for j in range(10):st+=line(1044+36*j,y+87,1074+36*j,y+42,'#daac4a',10)
        st+=label(1246,y+14,'封闭带',22,'#ffd883')
    if mode=='bridge':st+=line(890,y-101,914,y+94,'#8797a3',3)+label(1264,y+79,'近道 ↘',21,'#e4e7ea')
    return st
def poster(name,slug,top,desc,panels,footer):
    s='<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="1050" viewBox="0 0 1500 1050"><rect width="1500" height="1050" fill="#101923"/><g font-family="PingFang SC,Hiragino Sans GB,Microsoft YaHei,sans-serif">'
    s+=label(56,57,'潮 汐 线      /      第二稿     +     场面调度      /      '+name,20,'#ffbd67',600)
    s+=label(55,131,top,51,'#f6f1e8',750)+label(56,179,desc,24,'#bfcbd1')
    s+=label(1200,63,'行车方向      ⟶',24,'#e0e9ee')
    for j,(m,title,ex,mode,cars) in enumerate(panels):
        y=333+j*246
        s+=line(55,y-122,1441,y-122,'#344351',1)+label(58,y-57,m,23,'#ffbd67',650)+label(56,y-8,title,32,'#fbf5eb',700)
        for z,t in enumerate(ex.split('/')):s+=label(58,y+36+z*32,t,22,'#b9cbd5')
        s+=surface(y,mode)
        for row in cars:
            k,x,dy,*a=row
            s+=car(k,x,y+dy,*a)
    s+=line(55,950,1441,950,'#344351',1)+label(56,1004,footer,23,'#ffcb81',600)+label(1190,1004,'示意图   /   非等比例',20,'#99aeba')
    (D/(slug+'.svg')).write_text(s+'</g></svg>\n')
poster('01','pass','超过红车的黑车，下一镜去了哪儿？','黑甲看白顶条，黑乙看双琥珀灯。三行依次是出库、净超和分流后的相对位置。',[
('14     ·     00:51','先认清五辆车','黄领跑，白条在红后。/双灯落在蓝后。','',[('D',510,10),('B',680,10),('A',890,10),('R',1090,10),('Y',1300,10)]),
('18     ·     01:07','白条超到红前','先拍完车尾越过车头。/红没有反超。','',[('D',505,55),('B',665,55),('R',865,5),('A',1070,-40),('Y',1300,-40)]),
('19–22     ·     01:10–01:27','分隔岛一分为三','黑甲上外环，黑乙进货场。/红在下层独行。','split',[('D',955,72),('B',1150,72),('R',1110,4),('A',1000,-56),('Y',1240,-56)])],
'切镜条件    /    从红车内再看一次桥柱后的黄尾翼和白顶条，然后才能离开这条线。')
poster('02','rail','双灯抢在前面，为什么却出局？','蓝车和黑乙走右侧货场支路。双灯领先时，路线已经被实体护栏断开。',[
('26     ·     01:40','蓝左，双灯右','左侧通往港桥下穿道。/右侧通往过磅区。','rail',[('B',635,-36),('D',630,59)]),
('27     ·     01:44','双灯抢先','蓝收油。双灯虽然领先，/已经错过最后的并线口。','rail',[('B',803,-36),('D',1010,59)]),
('28–29     ·     01:48–01:55','两条路，两个结果','左道向下，蓝车驶出。/黑乙在铁路栏杆前停稳。','rail',[('B',1200,-36),('D',1130,59)])],
'离场条件    /    车厢横过两枚琥珀灯，后方有排队货车。黑乙不再参加港桥追逐。')
poster('03','impact','先让观众看到缺口，再让白条撞上去','蓝从支线并入黄与黑甲之间。虚线右侧的黄黑标记是封闭带，左边可以通行。',[
('47     ·     03:05','蓝车插入空位','先见蓝车后轴越线。/三车次序变成黄、蓝、甲。','works',[('A',531,5),('B',738,5),('Y',961,5)]),
('48–49     ·     03:10–03:18','两条轨迹分开','黄蓝过左开口。白条误入/右侧封闭带，未碰蓝车。','works',[('A',911,65),('B',1089,-49),('Y',1342,-49)]),
('50–52     ·     03:18–03:29','左前角压上矮墩','左灯灭、左轮抬、右侧着地。/最后在封闭带倒扣。','works',[('A',999,61,-14),('B',1205,-49),('Y',1360,-49)])],
'姿态说明    /    末格标首次接触点。倒扣后黑甲停在封闭带，双灯早已停在货场。')
poster('04','bridge','四车上桥，先让出空间，再甩尾','固定在顺行俯视。上方是行驶左道，蓝在上。下方是行驶右道，黄在下。红留在中道。',[
('56     ·     03:42','把后队接进来','灰跟在红后。蓝黄刚并到/桥面，仍比灰落后。','bridge',[('B',536,-56),('Y',536,73),('G',754,8),('R',1033,8)]),
('60     ·     03:58','外侧追平','反打时红在摄影机背后，/俯拍时她依然位于前方。','bridge',[('B',750,-56),('Y',750,73),('G',750,8),('R',1120,8)]),
('62     ·     04:05','净空，再偏航','灰先减速，蓝黄完全通过。/他再抢右侧近路，车尾左滑。','bridge',[('G',902,29,23),('B',1135,-56),('Y',1135,73),('R',1351,8)])],
'切镜条件    /    蓝黄最后一个后杠已过灰车一车身。随后才允许灰车横停，退出追逐。')

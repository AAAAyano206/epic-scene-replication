# Read by plan.py. Values refer to the stable 10.2 parent shot and the new source frames.
def extra(label,first,n,text,top=70,grade=0,count=None,**kw):
    a=take(label,first,n,text,top,grade,count,**kw)
    a.update(source='research/2026-12-15-redline/outputs/takes/'+label+'.mp4')
    return a
def view(n,offset,duration,beat,**kw):
    return orig(n,offset,duration,beat=beat,**kw)

# Gear change resolves in the wheel, then cut to the actual mirror threat.
change(33, view(33,0,42,'红车全侧，护栏向画左飞退'),
    extra('11-ignition',46,19,'手腕发力升挡，切在松手前',top=193,grade=11,count=23,left=245,width=896,height=420,style='lock'))
change(34,take('wheel',34,33,'红车右前轮满幅，轮毂转动，轮胎紧贴湿地',133,0,style='wheel',power=1.32,events=[[18,1,4,.07,2.3]]))

# See black chasing the blue car from two actual angles, with the same lane order.
change(38,view(38,0,35,'双灯在蓝车后面，灯影在地面拉长'),
    extra('19-block',0,29,'横向打开距离，蓝车保持靠镜一侧',count=35,grade=34,style='follow',power=1.24))
# A turn from the garage, an early glimpse of the yellow target, then return to the getaway.
change(51,view(51,0,27,'灰车车尾冲出坡道，回声跟进下个机位'),
    orig(52,0,20,first=1,count=23,beat='黄车的前轮已越过检查站，白条车从后面追上',style='pass',power=1.23),
    view(51,47,35,'回到灰车尾灯，它从地库弯心加速驶出'))
change(53,view(53,0,34,'看清蓝车后方紧追的双灯'),
    extra('19-block',38,26,'双灯想从远侧压上，蓝车占住内侧',count=32,grade=34,style='follow',power=1.24))
change(55,extra('19-block',71,27,'蓝车先拔出半个车身',count=40,grade=34,style='pass',power=1.25),
    extra('45-brake',62,52,'蓝车从水雾中向机位冲来，擦过画面右侧，追兵仍在后方',count=67,grade=201,style='pass',power=1.34,events=[[25,8,6,-.14,2.8]]))
# The last thing the static crossing sees is the train, followed by an entirely different roadside angle.
change(60,take('pier',7,95,'蓝车从远处冲入桥下，横摇跟过桥柱，蓝车出洞后一直远去',90,34,style='pass',power=1.37,events=[[31,-11,6,.17,3.0]]))
# Match cut to wet tunnel wall during the playback. Dialogue remains on its own clock.
change(71,view(71,0,32,'她听到维修席下令，视线保持向前',style='lock'),
    extra('38-daybreak',8,22,'隧道钠灯扫过红车车尾，高速下压的水雾亮起',count=27,grade=30,style='follow',power=1.13),
    view(71,54,27,'回到她的侧脸，录音里的人亲口交代了那句话',style='lock'))
# Ramp up the closing rate before the two cars make contact. Never cut the contact itself.
change(77,view(77,0,31,'司机盯住前方，双手保持转向',style='lock'),
    orig(76,0,14,first=57,count=17,left=198,top=232,width=928,height=435,beat='两个车头的距离进一步缩短',style='follow',power=1.22),
    view(77,45,19,'切回灰车司机最后一眼',style='lock'))
# The sunrise bridge must have two distinct readable sizes, with red ahead throughout.
change(97,view(97,0,33,'贴住红车后轮，气流和反光沿剐痕向后跑',style='wheel',power=1.28),
    take('arch-b',25,41,'从海上看整跨斜拉桥，桥塔遮过车身，红车在右，灰车落在左后',top=66,count=60,grade=54,style='wide',power=1.02),
    view(97,74,34,'回到右后轮，向后拉到尾翼',style='pass',power=1.21),
    extra('55-backlight',91,46,'跟到车尾，红车甩开水幕，车身迅速变小',top=64,count=52,grade=55,style='follow',power=1.13))
# A second axis reveals the height of the road, in the same lane order as the close chase.
change(30,take('ramp',4,41,'红左黄右，两车在整座港池上划过，桥面在远端转弯',58,30,count=55,style='wide',power=1.05))
# Discard the bad opening jump of the source. Keep the air wake after the car has left.
change(45,take('rush',12,64,'固定贴地机位，红车贴着右侧出画，纸片和水雾随后卷起',133,40,style='pass',power=1.36,events=[[39,10,6,.18,3.0]]))
change(62,take('spray',9,20,'黄车左行，后胎挤开水膜，排水沿轮拱甩出',135,202,style='wheel',power=1.21,events=[[10,2,4,.09,2.3]]),
    view(62,20,22,'黄车切回前跟，白条车仍压在车尾'))
change(79,view(79,0,35,'先看清黄车左行，黑车在远侧逼近'),
    take('spray',32,22,'轮胎撞进积水，后轮背后的水雾瞬间抬高',136,40,style='wheel',power=1.23,events=[[7,2,4,.07,2.4]]))
change(80,view(80,0,27,'黄车仍在靠近机位的一条车道'),
    orig(83,0,23,first=83,count=24,beat='回头看正压上来的两盏车灯，水幕只遮住靠内一侧',style='pass',power=1.15),
    view(80,50,37,'还原侧面视角，两车挤向同一段路面'))
# Do not repeat the front shot. Give the warning a second driver angle and then show the tyres.
change(82,view(82,0,24,'她确认余下的车道，喊出前方施工',style='lock'),
    take('spray',67,24,'紧贴车身看到身旁路面和排水带飞退',135,40,count=29,style='wheel',power=1.27))
change(83,orig(83,0,26,first=108,count=30,beat='黄车冲出水雾，白条车已贴近',style='pass',power=1.18),
    orig(84,0,18,first=30,count=22,beat='蓝车从弯里切入，岸边吊机留在远处',style='follow',power=1.12))
change(94,view(94,0,23,'先看两台车的尾灯，左蓝右黄'),
    take('wide-b',30,77,'拉到吊臂上空，远处还有整条码头，蓝黄两车沿泊位离开',102,53,count=77,style='wide',power=.93))
# Preserve the round blue headlights and the fixed roofs throughout the three-lane pass.
change(100,take('block',8,71,'正面反打，蓝车从画右、黄车从画左越过灰车，灰车落在中间车道',113,203,count=97,flip=True,style='pass',power=1.20,events=[[40,4,2,-.07,3.6],[56,-5,3,.08,2.6]]))
# The last reverse must not reintroduce both foreground flanks on the wrong sides.
# Start after they clear the active crop. The central chase car continues to recede.
change(103,orig(103,first=93,count=60,beat='蓝黄两车已驶出画框，灰车独自留在主桥中央，逐渐落远',style='wide'))

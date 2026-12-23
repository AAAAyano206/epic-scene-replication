"""Detailed production map. The HTML report, its PDF and the poster share this SVG."""
from html import escape
from base import dst

# Each row keeps its own test status. A dot never promotes an entire module.
def master():
    out = []
    put = out.append
    pale, sub, dark = '#f3f8fd', '#c1d3df', '#0b1e2b'
    mint, sky, violet, amber, coral = '#71e5c0', '#88ceff', '#cfbaff', '#ffcf7e', '#ffa083'
    put('''<svg xmlns="http://www.w3.org/2000/svg" id="production-map" width="3600" height="2480" viewBox="0 0 3600 2480" role="img" aria-labelledby="prod-title prod-desc">
<title id="prod-title">电影级视频生成 · 九层制作与研究全景图</title>
<desc id="prod-desc">用户需求进入导演和世界模型。物理与神经资产并行，汇入部件条件编码、生成、影视制作与独立验收。右侧为七步 RSI 返工流程。</desc>
<defs>''')
    for col in (mint,sky,violet,amber,coral):
        put(f'<marker id="arrow{col[1:]}" markerUnits="userSpaceOnUse" markerWidth="18" markerHeight="18" refX="16" refY="9" orient="auto"><path d="M1 1L17 9L1 17L5 9Z" fill="{col}"/></marker>')
    put('</defs>')
    def rect(x,y,w,h,fill,stroke='none',r=12):
        put(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="2" rx="{r}"/>')
    def text(x,y,s,n=27,c=pale,weight=500,limit=500,align='start'):
        put(f'<text x="{x}" y="{y}" font-family="Helvetica Neue, Arial, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" font-size="{n}" font-weight="{weight}" fill="{c}" text-anchor="{align}" data-limit="{limit}">{escape(s)}</text>')
    def path(d,c=mint,arrow=True,dash=False,width=4):
        head=f' marker-end="url(#arrow{c[1:]})"' if arrow else ''
        style=' stroke-dasharray="12 10"' if dash else ''
        put(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"{head}{style}/>')
    def note(x,y,s,c,w,n=25):
        if s[0]=='+':
            put(f'<circle cx="{x+6}" cy="{y-9}" r="6" fill="{c}"/>')
        else:
            assert s[0]=='?'
            path(f'M{x+6} {y-18}l9 9-9 9-9-9Z',c,False,False,2.8)
        text(x+29,y,s[1:],n,sub,450,w-30)
    def node(x,y,w,row,c):
        name,a,b=row
        put('<g class="operation">')
        rect(x,y,w,140,'#112b3a','#375466')
        rect(x+1,y+22,6,96,c,r=3)
        text(x+26,y+41,name,31,c,680,w-46)
        note(x+26,y+83,a,c,w-41)
        note(x+26,y+120,b,c,w-41)
        put('</g>')
    def title(x,y,n,s,c,tip,w=2790):
        rect(x,y,75,50,c,r=9)
        text(x+37,y+36,n,31,dark,760,69,'middle')
        text(x+99,y+37,s,34,pale,680,710)
        text(x+w-2,y+36,tip,25,c,520,w-570,'end')
    def row(y,data,c,step=570,w=510,join=True):
        for i,r in enumerate(data):
            x=70+i*step
            node(x,y,w,r,c)
            if i and join: path(f'M{x-step+w+4} {y+70}H{x-5}',c)
    def ribbon(y,msg,c=mint,x=70,w=2790):
        rect(x,y,w,64,'#10383b' if c==mint else '#20324b',c,10)
        text(x+w/2,y+43,msg,28,c,620,w-40,'middle')
    rect(0,0,3600,2480,'#081b28',r=0)
    rect(0,0,3600,181,'#102e40',r=0)
    text(70,54,'双索    /    VIRTUAL PRODUCTION    ·    2026.12.23',25,mint,680,1200)
    text(68,139,'电影级视频生成  ·  九层制作与研究全景图',63,pale,760,1390)
    text(1580,66,'用户输入',26,sky,680)
    text(1580,124,'自然语言需求   ＋   可选实拍参考',35,pale,680,650)
    path('M1830 139V163H40V320H65',sky)
    note(2320,63,'+有对应实验',mint,284,26)
    note(2580,63,'?拟接入或待验证',mint,335,26)
    path('M2320 117h93',coral,True,True)
    text(2434,126,'未通过，按首错返工',26,sub,500,400)
    rect(2990,36,550,107,'#433235','#91604d')
    text(3265,79,'当前基线   /   Rebar F',26,coral,650,490,'middle')
    text(3265,119,'四秒联合验收未通过',30,pale,680,500,'middle')
    title(70,192,'01','导演与制片',sky,'从参考时码到原创镜头表，锁定车序、驾驶位、动作动机与必须看清的接触')
    row(250,[
        ('读片与需求拆解','+时间码、动作、声音与授权','?Hypit 拆镜与多模态复核'),
        ('独立导演与剧本','+人物动机、冲突与脱围','?GPT-6.3-Astra 独立执导'),
        ('动作设计与摄影分镜','+分绕、横甩、翻滚与滑停','+景别、焦距、快门、追拍'),
        ('资产检索与版本锁定','+车型、轮距、挂点与驾驶位','?自动核验结构、材质与许可'),
        ('预演与跨镜连续性','+Switchyard · 对象与事件','?多代理交接车损、道具与车序')],sky)
    path('M2605 392V405H41V559H65',sky)
    title(70,425,'02','世界模型与空间重建',mint,'东方影都能力的二维逼近    /    面捕、动捕、虚拟摄影、扫描、DIT、实时预演、独立见证')
    row(489,[
        ('2D   实拍与表演','+实拍参考、时码、色彩核对','?HMC · MetaHuman · 动捕'),
        ('2.5D   相机与分层','+双目视差、光流、深度遮挡','?SAM 2 · CoTracker · 净底'),
        ('3D   有尺度的街区','+3DGS · 点云与近景网格','?同址多机位 · NeRF 对照'),
        ('生成式世界模型','+World Labs · Atlas 补景试验','+Cosmos · 深度与动作对照'),
        ('持续场景记忆','+机位复投、路缘与街角检查','?未见实拍机位与跨镜状态库')],mint)
    path('M2605 632V650',mint)
    ribbon(654,'统一世界状态      /      米制路口  ·  同一时钟  ·  相机位姿  ·  两台牵引车  ·  两根钢索  ·  金库  ·  警车  ·  部件编号  ·  损伤历史')
    path('M1465 719V739H40V875H65',violet)
    path('M1465 739V874H1495',amber)
    title(70,754,'03','物理求解与结构破坏',violet,'受力改变形状，形状再改变接触',1350)
    title(1500,754,'04','动态资产与神经渲染',amber,'外观可以变化，几何由物理状态决定',1360)
    def branch(x,c,rows):
        for i,r in enumerate(rows):
            col=i%3 if i<3 else 5-i
            bx=x+464*col
            by=817+177*(i//3)
            node(bx,by,423,r,c)
            if i in (1,2):path(f'M{bx-37} {by+70}H{bx-4}',c)
            if i in (4,5):path(f'M{bx+460} {by+70}H{bx+427}',c)
            if i==3:path(f'M{bx+211} 960V990',c)
    branch(70,violet,[
        ('刚体与多体动力学','+MuJoCo · 牵引与横滚','?PhysX · 分件碰撞面'),
        ('钢索、轮胎与路缘','+张力、滑移、法向冲量','+无辅助翻转与卸载'),
        ('车身与乘员','+左门旧伤、顶框与肩带','?门槛、顶梁、连接断裂'),
        ('材料与碎裂','?FEM / MPM · 塑性屈服','?钢化玻璃、二次撞击'),
        ('可微物理校准','?Warp · 梯度与差分对照','?材料反演、硬接触复算'),
        ('接触反馈与能量检查','+支点载荷、角速度与滑移','?车壳反冲、耗散与步长')])
    branch(1500,amber,[
        ('摄影测量与绑定','+车壳、轮组、部件网格','?同车型内部与材质扫描'),
        ('4DGS 动态表面','?绑定面片与局部坐标','?碎片脱离后重建对应'),
        ('逆向渲染','?分离照明、法线与粗糙度','?可微光栅与重投影检查'),
        ('神经材质与纹理','+受限颜色响应、残差试验','?按表面学习车漆与玻璃'),
        ('真实光照与反射','+环境映射、跟踪接触影','?路径追踪、新照明复测'),
        ('人物、车辆与环境融合','+Crosshaul · C3 · Light','?反射、遮挡与轮胎接地')])
    path('M281 1137V1153H1465',violet,False)
    path('M1711 1137V1153H1465',amber,False)
    path('M1465 1153V1216 M325 1216H2605',mint,False)
    put(f'<circle cx="1465" cy="1153" r="8" fill="{mint}"/>')
    for x in (325,895,1465,2035,2605):path(f'M{x} 1216V1233',mint)
    title(70,1160,'05','可学习的物理条件编码器',mint,'运动、接触、表面身份分别编码，按模型实际时间窗口聚合')
    row(1235,[
        ('空间条件','+深度、法线、光流、遮挡','?分离机身与物体运动'),
        ('物体与部件轨迹','+轮心、车门、挂点与锁盘','?跨遮挡身份重识别'),
        ('稀疏接触事件','+位置、法线、冲量与起止','?窗口内保留先后与峰值'),
        ('永久损伤记忆','+左门局部坐标、车顶行程','?二次撞击解锁新增车损'),
        ('时空一致性与可信度','+跟踪锚点、可见区间','?低置信度区域停止写入')],mint,join=False)
    for x in (325,895,1465,2035,2605):path(f'M{x} 1377V1403',mint)
    ribbon(1407,'多尺度条件融合      /      冻结视频骨干 → 训练空间、对象和事件分支 → 逐层注入去噪网络 → 逐路撤除复验      ·      待训练')
    path('M1465 1473V1487H40V1621H66',sky)
    title(70,1497,'06','生成式摄影与合成',sky,'同一动作保留自由生成、条件生成、实拍合成三组对照，防止画面改写运动')
    row(1559,[
        ('首帧与实拍参考','+2D 底片、2.5D 投影','+C3 首尾帧、Light 质感'),
        ('模型与外部控制','+MiniMax H3 · Cosmos','?可灵与 Seedance 原生白模'),
        ('扩散模型内部控制','+DiT 注意力、局部值向量','?ControlNet · LoRA · Adapter'),
        ('跨帧与多视角一致性','+G10 节奏、局部轨迹控制','?多视角共用部件记忆'),
        ('神经渲染与实拍合成','+限制重绘区域、检查轮廓','?分离材质残差与几何缓冲')],sky)
    path('M2605 1702V1715H40V1843H66',amber)
    title(70,1733,'07','影视工具与自动化制作',amber,'AI 调用脚本和作业接口    /    OpenUSD · Alembic · OpenEXR · OpenColorIO · OpenTimelineIO')
    row(1795,[
        ('资产与动态预演','+Blender · Python','?Maya · Unreal · Sequencer'),
        ('破坏、粒子与灯光','+火星、碎片、接触点回放','?Houdini · Katana · Arnold'),
        ('实时渲染与重建','+RTX · DLSS · DLAA 对照','?Omniverse · 多机位检查'),
        ('分层合成与调色','+遮罩、色彩与运动模糊','?Nuke · Fusion · Resolve'),
        ('剪辑、对白与声音','+FFmpeg · 分轨与声画同步','?Pro Tools · 母版回读')],amber)
    path('M2605 1938V1952H40V2096H65',mint)
    title(70,1970,'08','独立审片与联合验收',mint,'先看无标注原速，再看独立渲染慢放与状态曲线。重大穿帮或不可判都留在四秒')
    row(2033,[
        ('物理与结构','+首触、压溃、卸载、滑行','+查重叠施力与无因增伤'),
        ('摄影真实性','+车漆高光、玻璃、接地影','?未见照明与真实见证机位'),
        ('人物与车辆身份','+轮位、底盘、驾驶位与车损','?长遮挡后重现与双向追踪'),
        ('叙事、节奏与声音','+车序、景别、声线、碰撞声','?跨镜状态和对白盲审'),
        ('独立复验与判定','+新种子配对、公开数据对照','?留出路口与真人原速盲评')],mint)
    path('M2605 2176V2214',mint)
    ribbon(2218,'通过后逐档复验      /      4 秒关键碰撞   →   13 秒连续分绕与松索   →   64 秒完整追逐   →   5 分钟成片   →   原速、慢放、分轨与工程交付')
    rect(70,2312,2790,125,'#102e40',r=14)
    for i,(a,b) in enumerate([
       ('《双索》  /  Rebar F','1,440 Hz 求解 · 120 Hz 状态 · 24 fps 主镜'),
       ('左门旧伤  /  证据边界','凹陷 198.6 毫米，F30 后主机不可见'),
       ('车顶接地  /  仍缺冲击感','首次 1.650 秒，第二次约 1.975 秒'),
       ('倒扣滑行  /  片尾仍在运动','F48–95 纵向 18.23 米，末速 4.96 米/秒')]):
        x=98+693*i
        if i:path(f'M{x-25} 2333V2417','#436073',False,False,2)
        text(x,2361,a,26,sky,680,655)
        text(x,2405,b,26,pale,520,655)
    # The feedback track is separate from asset/data arrows.
    rect(2990,192,550,2245,'#261f29','#825246',17)
    text(3020,247,'09   RSI 递归自我改进',35,coral,720,500)
    text(3020,294,'候选算法与独立评审分开运行',26,sub,480)
    path('M2864 2103H2956V343H3021',coral,True,True)
    for i,(a,b,c) in enumerate([
        ('发现首个错误','定位版本、时刻、对象与部件','记录可见证据和不可判区间'),
        ('研究论文与开源实现','核对方法假设、接口与许可','给出失败预测和负对照'),
        ('提出可证伪的假设','只改一个主要变量','预先冻结预算、阈值与留出集'),
        ('修改代码与模型接口','候选补丁在隔离环境运行','先测遮挡、无接触与二次撞击'),
        ('多卡实验与重放','两台八卡 RTX 5090 按空闲调度','保留父版、报错和失败样本'),
        ('独立评测与自动否决','同预算搜索、重复采样与改写','新种子配对，检查跨场景退步'),
        ('经验归档与版本晋级','失败回滚，保留补丁与证据','通过才继承，跨代追踪原始基线')]):
        y=320+219*i
        rect(3025,y,480,173,'#362c34','#754e46')
        text(3050,y+47,f'{i+1:02}   {a}',30,coral,680,434)
        text(3050,y+100,b,25,pale,480,434)
        text(3050,y+141,c,25,sub,450,434)
        if i<6:path(f'M3265 {y+176}v39',coral)
    path('M3023 1785H2901V217',coral,False,True)
    for y in [217,450,779,1196,1522,1758]:
        path(f'M2901 {y}H2870',coral,True,True)
    path('M2901 779V730H1395V750',coral,True,True)
    text(3020,1878,'按首次出错的位置返工',30,coral,680,493)
    for i,s in enumerate(['01–02    车序、空间、机位与视差','03–04    受力、损伤、材质与光照','05–06    条件偏移、身份与生成','07–08    合成、声画与复核证据']):
        text(3020,1934+i*51,s,25,pale,540,485)
    path('M3020 2120H3505','#825246',False,False,2)
    text(3020,2172,'否决或不可判   ←   来自第 08 层',26,coral,680,485)
    text(3020,2232,'G0–G15 已做局部改写和自我否决。',25,sub,450,490)
    text(3020,2279,'连续多代稳定改善仍待验证。',25,sub,450,490)
    text(3020,2379,'实验状态按单项标记，未全链集成。',25,coral,580,495)
    put('</svg>')
    svg='\n'.join(out)
    (dst/'architecture.svg').write_text(svg+'\n')
    return svg

"""One vector master for the report, the interactive viewer and the wall chart."""
from html import escape
from base import dst, still

C = dict(mint='#73e4c0', sky='#86c9ff', violet='#c2adff', gold='#ffcb79',
         ember='#ff9670', white='#f2f6f6', dim='#bad0d8', soft='#8ca8b5')
W,H=2160,1488
def draw():
    o=[];put=o.append
    put(f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="master-name master-desc" id="master-map">
<title id="master-name">AI 虚拟制片全链路技术架构</title>
<desc id="master-desc">导演与预演确定统一时空，实拍、空间投影、碰撞求解三条路线共同进入生成合成。审片通过才交付，失败由 RSI 反馈至制作环节。</desc>
<defs>
<linearGradient id="paper" x1="0%" y1="0%" x2="100%" y2="90%"><stop stop-color="#0c2331"/><stop offset="0.55" stop-color="#081923"/><stop offset="1" stop-color="#081721"/></linearGradient>
<linearGradient id="ribbon"><stop stop-color="#134540"/><stop offset="1" stop-color="#102c34"/></linearGradient>
<linearGradient id="panel" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#213144"/><stop offset="1" stop-color="#112430"/></linearGradient>
<pattern id="gr" width="48" height="48" patternUnits="userSpaceOnUse"><path d="M48 0H0V48" fill="none" stroke="#a6d4e1" stroke-opacity=".042" stroke-width="1.4"/></pattern>''')
    for n,c in C.items():
        put(f'<marker id="tip-{n}" markerUnits="userSpaceOnUse" markerWidth="14" markerHeight="14" refX="12" refY="7" orient="auto"><path d="M0 1L13 7L0 13L3 7Z" fill="{c}"/></marker>')
    put('</defs><rect width="2160" height="1488" fill="url(#paper)"/><rect width="2160" height="1488" fill="url(#gr)"/>')
    def rect(x,y,w,h,fill,stroke='none',r=10,sw=1.65):
        put(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
    def t(x,y,txt,size=24,c='white',wt=500,align='start',spacing=0,limit=0):
        cap=f' data-limit="{limit}"' if limit else ''
        put(f'<text x="{x}" y="{y}" font-family="Helvetica Neue, Arial, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" font-size="{size}" font-weight="{wt}" text-anchor="{align}" letter-spacing="{spacing}" fill="{C.get(c,c)}"{cap}>{escape(txt)}</text>')
    def line(d,c='mint',arrow=True,dash=False,sw=3):
        end=f' marker-end="url(#tip-{c})"' if arrow else ''
        pat=' stroke-dasharray="10 8"' if dash else ''
        put(f'<path d="{d}" fill="none" stroke="{C.get(c,c)}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"{end}{pat}/>')
    def dot(x,y,c='mint',r=5):
        put(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{C.get(c,c)}"/>')
    def item(x,y,s,c='mint',sz=22,limit=0):
        if s[0]=='+':dot(x+6,y-8,c,5.2)
        elif s[0]=='?':line(f'M{x+6} {y-15}l7 7l-7 7l-7 -7Z',c,False,False,2)
        else:raise ValueError(s)
        t(x+24,y,s[1:],sz,'dim',400,limit=limit)
    # Header and status legend. A marker belongs only to its own line.
    for j in range(3):line(f'M{68+j*15} 52l12 -21','mint',False,False,7)
    t(130,50,'AI   /   VIRTUAL PRODUCTION    ·    SYSTEM ARCHITECTURE',20,'mint',650,spacing=2.1)
    t(63,121,'AI 虚拟制片全链路技术架构',60,'white',730,spacing=1)
    t(2091,56,'高端电影质感视频生成    /    技术提案',25,'white',630,'end')
    item(1340,113,'+项目已试验','mint',22)
    item(1559,113,'?拟接入或待验证','mint',22)
    line('M1822 105H1882','ember',True,True,3)
    t(1899,113,'未通过，退回修改',22,'dim')
    xx=[66,586,1106,1626];bw=466
    def card(x,y,no,title,a,b,c='mint',fill='#112b38',stroke='#385665'):
        rect(x,y,bw,148,fill,stroke)
        t(x+23,y+43,no,23,c,700,spacing=1)
        t(x+78,y+44,title,30,'white',670,limit=370)
        item(x+24,y+86,a,c,23,402);item(x+24,y+121,b,c,22,402)
    card(xx[0],164,'01','用户需求与实拍参考','+故事目标、人物与动作、授权范围','+参考拆镜 · 时间码 · 素材校验')
    card(xx[1],164,'02','导演与制片代理','+剧本、分镜、车序与表演动机','?Hypit · 导演代理 · 声画规划')
    card(xx[2],164,'03','虚拟摄影与动态预演','+Blender · Python · 机位与焦距','?Maya · Unreal Engine · Sequencer')
    card(xx[3],164,'04','场景与镜头调度','+Switchyard · 对象 ID · 事件状态','?按遮挡、视差和接触分配制作路径')
    for x in xx[:-1]:line(f'M{x+bw+2} 238h48')
    line('M1859 313V347')
    rect(66,350,2026,90,'url(#ribbon)','#479985',8)
    t(94,406,'统一时空',33,'mint',680)
    line('M272 370v50','#488d88',False,False,2)
    t(303,404,'同一时间码',27,'white',610)
    t(498,404,'相机位姿',27,'white',610)
    t(670,404,'角色与车型',27,'white',610)
    t(870,404,'接触事件',27,'white',610)
    t(1041,404,'永久车损',27,'white',610)
    for x in [468,640,840,1012]:dot(x,395,'mint',3.8)
    line('M1203 370v50','#488d88',False,False,2)
    t(1232,404,'120 Hz 物理时钟',25,'mint',650);t(1450,404,'→',30,'mint',650)
    t(1506,404,'24 fps 生成画面',25,'white',600);t(1739,404,'→',30,'mint',650)
    t(1795,404,'逐帧核对动作与外观',25,'white',600)
    line('M93 441V935','#638092',False,False,3)
    def lane(y,c,shade,border,code,name,icon,parts):
        cy=y+80
        line(f'M93 {cy}H142',c);dot(93,cy,c,6)
        rect(145,y,274,160,shade,border)
        x=169
        put(f'<g transform="translate({x},{y+21})" stroke="{C[c]}" stroke-width="2.9" stroke-linejoin="round" fill="none">')
        put(icon);put('</g>')
        t(x+87,y+68,code,44,c,730)
        t(x,y+130,name,28,'white',640,limit=225)
        for k,(title,a,b) in enumerate(parts):
            bx=461+414*k
            line(f'M{bx-39} {cy}H{bx-4}',c)
            rect(bx,y,372,160,'#102632',border,8)
            t(bx+21,y+47,title,28,c,650,limit=335)
            item(bx+21,y+94,a,c,22,315)
            item(bx+21,y+130,b,c,21,315)
        line(f'M1663 {cy}H1710',c)
    lane(473,'mint','#103c3a','#39766a','2D','实拍与表演',
      '<rect x="1" y="6" width="61" height="46" rx="4"/><path d="M10 14h9m-9 7v-7m43 0h-9m9 0v7m-43 15v8h9m34-8v8h-9"/><circle cx="32" cy="29" r="12"/>',
      [('表演与底片分离','?HMC 面捕 · MetaHuman','?MotionBuilder · 多机位见证'),
       ('遮罩与长程跟踪','?SAM 2 · CoTracker','+RAFT 光流 · 旧伤锚点配准'),
       ('摄影外观与修复','+Crosshaul · C3 · Light','?Photoshop · Silhouette')])
    lane(664,'sky','#132f48','#3a6083','2.5D','空间分层与投影',
      '<path d="M0 17L32 1l32 16-32 16Z M0 30l32 16 32-16 M0 43l32 16 32-16"/>',
      [('相机反解与深度','+双目视差 · 点云 · 尺度校准','?Depth Anything V2'),
       ('街区重建与补景','+3DGS · Atlas 世界模型','?同址多视角 · 留出机位复核'),
       ('虚拟拍摄与视差','+实拍街景投影 · 深度遮挡','?窗面反射 · 环境扫光 · 净底')])
    lane(855,'violet','#302846','#675987','3D','结构与动力学',
      '<path d="M3 15L32 1l29 14v32L32 61 3 47Z M3 15l29 15 29-15M32 30v31"/><path stroke-dasharray="5 4" d="M3 47l29-15 29 15M32 1v31"/>',
      [('数字资产与绑定','+车体网格 · 悬架 · 索具挂点','?ZBrush · Mari · Substance 3D'),
       ('接触与结构破坏','+轮胎形变 · 索力 · 车损历史','?Houdini · 显式有限元 · 玻璃'),
       ('灯光与分层渲染','+DLSS 超采样 · DLAA 抗锯齿','?Katana · Arnold · RenderMan')])
    rect(1714,473,378,542,'url(#panel)','#ccaa68')
    t(1737,519,'05',24,'gold',700);t(1789,520,'受控生成与合成',29,'white',680)
    put(f'<image href="{still("f35")}" x="1735" y="545" width="336" height="156" preserveAspectRatio="xMidYMid slice"/>')
    t(1736,731,'《双索》   G15   /   F35   ·   研究样片',19,'dim',540,limit=332)
    line('M1736 751h333','#475a67',False,False,1.4)
    for i,tag in enumerate(['+MiniMax H3 · 首尾帧引导','+Cosmos · 深度 / 分割 / 边缘','+DiT 注意力 · 局部值向量','?LoRA / ControlNet 适配','?Nuke / Fusion 分层合成']):
        item(1738,793+i*40,tag,'gold',21.6,306)
    line('M1859 1017V1052','gold')
    card(xx[3],1055,'06','摄影与声音','+镜头节奏 · 快门 · 分轨声效','?Resolve Studio · Pro Tools','gold')
    card(xx[2],1055,'07','剪辑与母版','+FFmpeg · 剪辑时间线 · 审片版','?场景线性调色 · 多通道母版','gold')
    card(xx[1],1055,'08','独立视觉与物理验收','+原速 / 慢放 · 盲审 · 长程配准','+穿模、旧伤或接触不可判即退回','gold','#302d25','#b89654')
    card(xx[0],1055,'09','通过后交付','?电影母版、播放版、工程与分轨','?4 秒 → 13 秒 → 64 秒 → 5 分钟','mint','#123b38','#489581')
    for x in xx[1:]:line(f'M{x-2} 1129h-48','mint' if x==586 else 'gold')
    t(560,1108,'通过',19,'mint',600,'middle')
    # Branch for rejected work travels outside the main sequence.
    line('M819 1205V1245','ember',True,True);t(838,1234,'否决',20,'ember',650)
    rect(66,1248,466,112,'#102632','#385665',8)
    t(90,1290,'《双索》  G12–G15 实验记录',24,'white',650)
    t(94,1333,'8 次生成   /   4 轮否决   /   未扩片',23,'ember',600)
    rect(586,1248,1506,112,'#2c2727','#955d48',8)
    t(612,1292,'RSI 递归改进',27,'ember',670)
    t(612,1330,'受限反馈实验',20,'dim')
    for i,(name,hint) in enumerate([('定位失败帧','部件、时间与证据'),('检索公开研究','论文摘要与运算筛选'),('编译推理算子','42 个表达式 · GPU 自检'),('新种子配对','冻结标准再审片')]):
        left=[850,1156,1472,1824][i]
        line(f'M{left-63} 1304h40','ember')
        t(left,1291,name,25,'white',640)
        t(left,1332,hint,20.5,'dim')
    line('M2094 1304H2125V395H2096','ember',True,True,3)
    t(66,1425,'管线与算力',23,'soft',650)
    for x,head,desc in [(266,'场景 / 剪辑 · 拟接入','OpenUSD · OpenTimelineIO'),(747,'光色 / 分层 · 拟接入','OpenColorIO · OpenEXR'),(1205,'制片 / 版本 · 拟接入','Flow Production Tracking · Perforce'),(1756,'服务器配置 · 按空闲调度','2 台 × 8 卡 · RTX 5090')]:
        line(f'M{x-23} 1396v60','#435966',False,False,2)
        t(x,1414,head,20,'soft',600)
        t(x,1451,desc,23,'white',530)
    put('</svg>')
    return ''.join(o)

def master():
    svg=draw()
    (dst/'architecture.svg').write_text(svg+'\n')
    return svg

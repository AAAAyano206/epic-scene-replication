
const $=id=>document.getElementById(id),v=$('player'), road='../2026-12-14-harbor-transfer/',photo='../2026-12-14-harbor-views/shots/'
const movies=[
 ['18 秒连播','outputs/harbor-18s.mp4','三段独立测试依次为雨后街口混剪（含一秒 H3）、另一条道路的白天跟拍、单车撞上路障后侧翻。最后一段使用编排的形变与运动，未模拟多车连锁碰撞。'],
 ['三维剪辑','outputs/edit-6s.mp4','先看右侧公交，再看红车尾灯和银车制动。侧前机位里黑车有意驶过镜头，切回高处后重新辨认四辆车。'],
 ['高机位','outputs/direct-6s.mp4','固定跟拍参照。时间按钮对应三维时间线。观察红车、银车刹车灯的先后和黑车的相对位置。'],
 ['三路对照','outputs/methods.mp4','左为直接渲染，中间为首尾帧，右为整段参考。共用直渲拟音。首尾帧原片从 158 帧均匀抽到 144 帧，比较时以六秒版为准。'],
 ['首尾帧','outputs/h3-anchors-6s.mp4','四辆主车大致可辨，公交并线时机偏晚。下方按钮对应直渲中的指定时刻。'],
 ['整段参考','outputs/h3-reference-6s.mp4','失败样例。中段跟拍朝右侧店面偏移，主车离开画框。'],
 ['剪辑再生成','outputs/edit-h3/h3-reference-6s.mp4','多机位剪辑作为整段参考。对照直渲剪辑检查低机位和每次切点。'],
 ['两城对照',road+'outputs/roads.mp4','左为雨后港城，右为白天市场街。两边共享机位、时刻及四辆主车的轨迹。'],
 ['市场街',road+'outputs/market-6s.mp4','日间分隔式道路。注意红色自行车道和中央护栏，观察黑车是否依旧顺利超过红车。'],
 ['市场街生成',road+'outputs/market-h3/h3-anchors-6s.mp4','用市场街直接渲染片的首尾帧再生成，检查交通参与者的位置、顺序与车辆身份。'],
 ['侧翻','outputs/incident-6s.mp4','独立的事故镜头。第 1.20 秒发生撞击，随后观察车头压缩、侧翻、碎片和滑行。'],
 ['一秒回剪','outputs/select-6s.mp4','只把生成版第 102 至 125 帧的低角度超车镜头放回三维剪辑的第 52 至 75 帧。其余五秒和整条声音使用三维版。'],
 ['切点核对','outputs/edit-comparison.mp4','从左到右依次为三维剪辑、H3 整段再生成、回剪一秒的版本。重点比较约 2.17 秒和 3.17 秒的切换。'],
 ['车辆与人群',road+'outputs/scale-6s.mp4','三秒跟拍高密度道路，三秒斜俯拍步行人群。两个场景分别建有 120 辆行驶车辆和 110 位参与者，未配音。']
]
function seek(sec){v.pause();v.currentTime=Math.max(0,Math.min(sec,(v.duration||6)-1/24))}
function addButton(parent,label,fn){const b=document.createElement('button');b.textContent=label;b.onclick=fn;$(parent).appendChild(b);return b}
function selectMovie(idx){
 const [title,src,desc]=movies[idx]
 if(v.getAttribute('src')!==src){v.pause();v.removeAttribute('poster');v.src=src;v.load()}
 Array.from($('playlist').children).forEach((b,i)=>b.setAttribute('aria-pressed',i===idx))
 $('notes').textContent=desc;$('beats').replaceChildren()
 const beats=idx===13?[[0,'车辆'],[72,'人群']]:idx===0?[[0,'追车'],[144,'换街'],[288,'侧翻']]:idx===10?[[0,'接近'],[29,'撞击'],[42,'翻转'],[90,'滑行']]:[[0,'起点'],[15,'公交并线'],[28,'红车制动'],[39,'银车制动'],[57,'黑车追平'],[143,'尾帧']]
 beats.forEach(([frame,label])=>addButton('beats',label+' · '+(frame/24).toFixed(2)+'s',()=>seek(frame/24)))
}
movies.forEach(([label],i)=>addButton('playlist',label,()=>selectMovie(i)));selectMovie(0)
$('back').onclick=()=>seek((Math.round(v.currentTime*24)-1)/24)
$('forth').onclick=()=>seek((Math.round(v.currentTime*24)+1)/24)
for(const [id,key] of [['silent','muted'],['loop','loop']])$(id).onclick=()=>{$(id).setAttribute('aria-pressed',v[key]=!v[key])}
$('slow').onclick=()=>{v.defaultPlaybackRate=v.playbackRate=v.playbackRate===1 ? 0.5 : 1;$('slow').setAttribute('aria-pressed',v.playbackRate===.5)}
function time(){const n=Math.max(0,Math.min(Math.floor(v.currentTime*24+.0001),Math.round((v.duration||6)*24)-1));$('time').textContent=v.currentTime.toFixed(3)+' s　/　F '+String(n).padStart(3,'0')}
v.ontimeupdate=time;v.onseeked=time;v.onloadedmetadata=time
function gallery(id,items){for(const [file,label] of items){const f=document.createElement('figure'),a=document.createElement('a'),img=new Image(),c=document.createElement('figcaption');a.href=file;img.src=file;img.alt=label;img.loading='lazy';c.textContent=label;a.appendChild(img);f.append(a,c);$(id).appendChild(f)}}
gallery('views',['skyline','street','low','detail','rain','night'].map((s,i)=>[photo+s+'.png',['街区全景','对街回望','贴车低机位','车身近景','雨后反打','夜间街灯'][i]]))
gallery('scale',[[road+'shots/overhead-120.png','垂直俯拍　·　120 辆露出'],[road+'shots/follow-120.png','斜后跟拍　·　40 辆露出']])
gallery('variants',[['outputs/direct/0053.png','原调度　·　2.21 秒'],[road+'shots/delayed/0053.png','公交晚一秒　·　2.21 秒']])
gallery('people',[[road+'shots/promenade/crowd-initial-0048.png','初版　·　建筑遮挡'],[road+'shots/promenade/promenade-0048.png','修订　·　斜俯取景']])

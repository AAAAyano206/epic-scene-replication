'use strict';
const $=id=>document.getElementById(id),film=$('film'),pane=$('pane'),{rows,scenes,issues,sources,voices}=window.ROOM;
const pad=(n,l=2)=>String(n).padStart(l,'0'),tc=f=>pad(Math.floor(f/1440))+':'+pad(Math.floor(f/24)%60)+':'+pad(f%24);
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const file=p=>'../../'+p, link=(p,t)=>p?'<a href="'+esc(p)+'" target="_blank" rel="noopener">'+esc(t)+'</a>':'';
function cue(p){const [m,s]=p.time.split(':').map(Number);return p.time==='02:15'?rows[65].at+3:(m*60+s)*24}
const names=['道口','车顶','擦碰','跳动','挤车','玻璃','呼救','出口','码头','重影','采访'];
const tabs=['01 需求','02 剧本','03 分镜与词','04 技术','05 复盘','06 下一稿'];
let current=-1, active=-1, selected=0, until=null,query='',localFrame=0;
const bound=f=>Math.min(7199,Math.max(0,f)), index=f=>rows.findIndex(r=>r.at+r.frames>f);
const btn=(text,type,n)=>'<button data-'+type+'="'+n+'">'+esc(text)+'</button>';
const line=l=>'<div class="line">'+btn(tc(Math.round(l.start*24)),'jump',Math.round(l.start*24))+'<b>'+esc(l.role)+'</b>　'+esc(l.text)+(l.repeat?'　<small>原音重播</small>':'')+'</div>';
function haltOthers(except){document.querySelectorAll('video,audio').forEach(v=>{if(v!==except)v.pause()})}
document.addEventListener('play',e=>{if(e.target.matches('audio,video'))haltOthers(e.target)},true);
function go(frame,play=false,end=null){
 const f=bound(frame);haltOthers(null);until=end;film.currentTime=(f+.15)/24;sync(f);
 if(play)film.play().catch(()=>{$('talk').textContent='请使用放映区播放键继续。'});
}
function sync(f){
 localFrame=bound(f);$('time').textContent=tc(localFrame);
 const n=index(localFrame);if(n===current)return;
 current=n;const r=rows[n];$('shot').textContent='SHOT　'+pad(n+1,3)+' / 139　·　'+r.take;
 $('label').textContent=r.screen;$('talk').textContent=r.dialog.map(i=>voices[i-1].role+'　“'+voices[i-1].text+'”').join('　')||'本镜无对白字幕';
 $('previous').disabled=n===0;$('next').disabled=n===138;
 [...$('stripe').children].forEach((el,i)=>el.classList.toggle('on',scenes[i].first<=r.n&&r.n<=scenes[i].last));
 [...$('chips').children].forEach((el,i)=>el.classList.toggle('on',issues[i].first<=r.n&&r.n<=issues[i].last));
 if(active===2)renderShot();
}
function update(){
 if(film.seeking)return;let frame=Math.floor(film.currentTime*24+.0001);
 if(until!==null&&frame>=until){let last=until-1;until=null;go(last);return}
 sync(frame)
}
film.ontimeupdate=film.onseeked=update;
function tick(){if(!film.paused){update();requestAnimationFrame(tick)}}film.onplay=()=>requestAnimationFrame(tick);
film.onended=()=>{until=null;sync(7199)};
$('previous').onclick=()=>go(rows[Math.max(0,current-1)].at);$('next').onclick=()=>go(rows[Math.min(138,current+1)].at);
$('back').onclick=()=>go(localFrame-1);$('forward').onclick=()=>go(localFrame+1);
$('once').onclick=()=>go(rows[current].at,true,rows[current].at+rows[current].frames);
$('half').onclick=()=>{film.playbackRate=film.playbackRate===1?.5:1;$('half').textContent=film.playbackRate===1?'半速':'恢复原速'};
$('all').onclick=()=>{film.playbackRate=1;$('half').textContent='半速';go(0,true)};
$('nav').innerHTML=tabs.map((v,i)=>btn(v,'tab',i)).join('');
$('stripe').innerHTML=scenes.map(s=>'<i title="'+s.title+'" data-jump="'+s.at+'" style="flex:'+(s.end-s.at)+'"></i>').join('');
$('chips').innerHTML=issues.map((p,i)=>'<button data-issue="'+i+'"><span>'+p.time+'</span>'+names[i]+'</button>').join('');
function tab(i){
 active=i;[...$('nav').children].forEach((el,n)=>el.classList.toggle('on',n===i));
 pane.innerHTML='';
 if(i===0)overview();if(i===1)story();if(i===2)shots();if(i===3)tech();if(i===4)review();if(i===5)draft();
}
function overview(){
 const src=Object.values(sources);
 pane.innerHTML='<div class="tag">BRIEF　/　原需求与实际执行</div><h2>让人看懂，追兵怎样输掉每一次机会。</h2>'+
 '<p class="lead">一条需求交给系统，完成五分钟原创豪车追逐、人物对白、音效、分镜和返修。女儿能否赶在渡轮离港前，把父亲事故的双轨原卡交给记者？</p>'+
 '<div class="box"><b>第六版未通过动作验收</b><p>白条追错目标、蓝车抢过道口、黄车被挤、灰车错过出口，四件事都需要空间和后果。成片有些地方只听见结论。这里只回放原版，改写稿单列。</p></div>'+
 '<h3>从哪一步看起</h3><article>'+btn('02　读实际台本','tab',1)+'<p>10 场，57 个字幕时间窗。对照第四版导演稿、第五版改词和第六版剪辑表。</p>'+
 btn('03　看当前镜头的输入与输出','tab',2)+'<p>139 段剪辑，83 份入剪文件，'+src.filter(s=>s.prompt).length+' 份可追溯动态指令，'+src.filter(s=>s.image_prompt).length+' 份可追溯图像指令。可听原始干声，看参考图、生成素材和成片首中末帧。</p>'+
 btn('04　看技术和前后版本','tab',3)+'<p>原片、白条合成、配音、运动预演与剪辑对照。自动评分只回答测过的项目。</p>'+
 btn('05　看十一处同帧复盘','tab',4)+'<p>一条 88.58 秒分屏包含全部十一处。上方为入剪画幅，下方为实际交付。</p>'+
 btn('06　看重写稿','tab',5)+'<p>另列下一版动作、镜位和收镜条件，尚未送入生成模型。</p></article>'+
 '<div class="lineage">'+link('../2026-12-15-blackbox/director.md','原始导演稿')+link('../2026-12-16-pickup/edit.json','实际剪辑表')+link('trace/sources.json','生成记录')+link('../2026-12-14-reference-review/README.md','四条参考片既有研究')+'</div>';
}
function story(){
 pane.innerHTML='<div class="tag">SCRIPT　/　按第六版重建</div><h2>同一张卡，两个声音</h2><p>场名与动作概括本次整理。对白来自实际字幕。点击每句前的时间播放，全片与本页共用时间线。</p><div class="lineage">'+link('../2026-12-15-blackbox/director.md','保留原导演稿')+link('screenplay.md','完整台本')+link('performance.md','全部表演指令')+'</div>'+
 scenes.map((s,i)=>'<article><div class="bar"><h3>'+pad(i+1)+'　'+s.title+'</h3>'+btn(tc(s.at)+' ▶','jump',s.at)+'</div><p>'+s.plot+'</p><details '+(s.first<=current+1&&current+1<=s.last?'open':'')+'><summary>对白　·　镜 '+s.first+'–'+s.last+'</summary>'+voices.filter(l=>l.start*24>=s.at&&l.start*24<s.end).map(line).join('')+'</details><div class="muted">复核　'+s.gap+'</div></article>').join('');
}
function shots(){
 pane.innerHTML='<div class="bar"><span class="tag">SHOT LOG　/　跟随放映</span>'+link('prompts.md','全部提示词 ↗')+'</div><input id="search" placeholder="按镜号、时码、车辆、台词或素材名查找"><select id="pick" aria-label="跳到指定镜头"></select><div id="detail"></div>';
 $('search').value=query;$('search').oninput=e=>{query=e.target.value;options()};
 $('search').onkeydown=e=>{if(e.key==='Enter'&&$('pick').value)choose(+$('pick').value)};
 $('pick').onchange=e=>{if(e.target.value)choose(+e.target.value)};renderShot()
}
function choose(n){query='';$('search').value='';go(rows[n-1].at);options()}
function options(){
 const q=query.trim().toLowerCase();
 let list=rows.filter(r=>[r.take,r.screen,r.beat,tc(r.at),pad(r.n,3),...r.dialog.map(d=>voices[d-1].text)].join(' ').toLowerCase().includes(q));
 $('pick').innerHTML=(q?'<option value="">'+list.length+' 段匹配，选择后定位</option>':'')+list.map(r=>'<option value="'+r.n+'" '+(!q&&r.n===current+1?'selected':'')+'>'+pad(r.n,3)+'　'+tc(r.at)+'　'+r.screen+'</option>').join('');
}
function renderShot(){
 options();let r=rows[current],s=sources[r.source];const a=r.first/24,b=(r.first+r.count)/24;
 const text=(title,v)=>'<details open><summary>'+title+'</summary><pre>'+esc(v||'无可核验原文，未补写。')+'</pre></details>';
 let refs=[...new Set([s.reference,...(s.conditions||[]).map(k=>k.path)].filter(Boolean))];
 $('detail').innerHTML='<div class="bar"><span class="tag">#'+pad(r.n,3)+'　'+tc(r.at)+' — '+tc(r.at+r.frames)+'</span>'+btn('放本镜','clip',r.n)+'</div><h3>'+r.screen+'</h3>'+
 '<a href="outputs/frames/'+pad(r.n,3)+'.jpg" target="_blank"><img alt="成片首、中、末" src="outputs/frames/'+pad(r.n,3)+'.jpg"></a><small>成片首帧　／　中帧　／　末帧　 ·　点击放大</small>'+
 '<div class="box"><b>原剪辑备注</b>　'+esc(r.beat||'当时未填写')+'<p class="meta">源 '+r.first+'–'+(r.first+r.count-1)+' 帧 → '+r.frames+' 帧　·　'+(r.count/r.frames).toFixed(3)+' ×　·　左上角 '+r.left+', '+r.top+'　·　裁至 '+r.width+' × '+r.height+'　·　'+(r.flip?'翻转':'无翻转')+'　·　调色 '+r.grade+'</p></div>'+
 r.dialog.map(j=>{let l=voices[j-1];return '<div class="pill">'+line(l)+'<details><summary>试听干声与表演指令　·　'+l.voice+'</summary><p>'+esc(l.direction)+'</p><small>朗读输入　'+esc(l.spoken)+'<br>'+l.model+'　·　'+l.code+'　·　种子 '+l.seed+'　·　'+l.room+'　·　'+l.tempo+' ×</small><audio controls preload="none" src="'+l.file+'"></audio></details></div>'}).join('')+
 '<div id="assets"><h3>输入 '+pad(s.id)+'　·　'+esc(r.take)+'</h3><div class="muted">'+esc(s.model)+'<br>'+esc(s.mode)+'　·　种子 '+(s.seed??'未知')+'</div><p>'+esc(s.notes)+'</p>'+
 '<div class="lineage">'+link(file(r.source),'入剪素材 ↗')+link(file(s.origin),'上游文件 ↗')+s.links.map(t=>link(file(t.path),t.label)).join('')+'</div><video id="raw" src="'+file(r.source)+'" controls playsinline preload="none"></video><div class="btns"><button id="range">原速看所取区间</button><button id="fullraw">看完整入剪素材</button></div>'+
 '<details><summary>查看图像条件　·　'+refs.length+' 个文件</summary>'+refs.map(ref=>'<a target="_blank" href="'+file(ref)+'"><img loading="lazy" src="'+file(ref)+'" alt="原始条件图"></a><small>'+esc(ref.split('/').pop())+'</small>').join('')+'</details>'+
 text('图像指令原文'+(s.image_model?'　·　种子 '+s.image_seed:''),s.image_prompt)+text('动态指令原文',s.prompt)+'<details><summary>参数、证据与哈希</summary><pre>'+esc(JSON.stringify({image_model:s.image_model,parameters:s.parameters,conditions:s.conditions,origin:s.origin,sha256:s.output_sha256,provenance:s.provenance},null,2))+'</pre></details></div>';
 let raw=$('raw'),cut=false;
 $('range').onclick=()=>{cut=true;raw.currentTime=a;raw.play()};$('fullraw').onclick=()=>{cut=false;raw.currentTime=0;raw.play()};
 function stop(){if(cut&&raw.currentTime>=b){cut=false;raw.pause();raw.currentTime=b-1/24}else if(cut&&!raw.paused)requestAnimationFrame(stop)}
 raw.onplay=()=>requestAnimationFrame(stop);
}
const v4='../2026-12-15-blackbox/',v5='../2026-12-15-recast/',v6='../2026-12-16-pickup/';
function tech(){
 const examples=[
 ['本次 · 入剪素材与放映画面','outputs/eleven-cuts.mp4','同一源帧上下排列，保留第六版声音。上面是剪辑读取的文件，部分已经做过后期。这里的速度与放映一致。'],
 ['运动预演 · 桥上六车调度',v4+'motion/bridge-previs.mp4','Blender 与 Python 预演车序。速度表用于声音设计。预演没有逐帧约束生成画面，导流岛和两条路仍需实拍式主镜。'],
 ['第四版 · 后来被撤下的擦碰',v4+'outputs/takes/gouge.mp4','这里看的是早先生成的擦碰候选。为避免下镜车身完好，第五版撤掉了接触。第六版沿用近失。'],
 ['第四版 → 第五版 · 画面对照',v5+'outputs/picture-ab.mp4','调整桥向、座位、标记与车形。多处更清楚，桥型仍跳变。600 个同刻单帧的画质均值从 0.5820 降至 0.5716。'],
 ['第四版 → 第五版 · 对白对照',v5+'outputs/performance-ab.mp4','七角色分配独立声线。异人分辨从 73.52% 升到 98.39%，同人一致从 98.51% 降至 84.98%。声纹数据无法衡量演技。'],
 ['第五版 · 撞击原速与慢放',v5+'outputs/impact-1x-05x.mp4','刚体碎片投影、白条跟踪、轮毂与火光压暗。首撞、翻滚、残骸没有共享一辆会持续变形的车。'],
 ['第五版 → 第六版 · 三处局部返修',v6+'outputs/picture-ab.mp4','替换车外提箱、过桥、下穿等 10 个位置，共 494 帧。其余 6706 帧沿用，原声保留。没有重拍后半段。']
 ];
 pane.innerHTML='<div class="tag">BEFORE / AFTER</div><h2>技术做了什么，留下什么</h2><p>只展示本项目已有输出。点击任一项播放，整片会暂停。</p><div class="lineage">'+link('technology.md','技术与证据')+link('motion/README.md','运动实测')+link(v5+'voice-bench/README.md','声纹评测')+'</div>'+
 examples.map(([title,path,desc],i)=>'<article><div class="bar"><h3>'+esc(title)+'</h3>'+link(path,'单独打开 ↗')+'</div><p>'+esc(desc)+'</p><details '+(i?'':'open')+'><summary>播放对照</summary><video controls playsinline preload="none" src="'+path+'"></video></details></article>').join('');
}
function review(){
 const p=issues[selected],start=cue(p);
 let pics={1:'roof-0215',3:'motion-0305',8:'motion-0415',9:'ghost-0439'},pic=pics[selected];
 pane.innerHTML='<div class="bar"><span class="tag">NOTE '+pad(selected+1)+'　 /　 '+p.time+'　·　镜 '+p.first+'–'+p.last+'</span><div class="btns">'+btn('上一处','issue',(selected+10)%11)+btn('下一处','issue',(selected+1)%11)+'</div></div><h2>'+p.title+'</h2><p>'+p.seen+'</p>'+
 '<div class="btns">'+btn('回放前后文','window',selected)+btn('停在反馈时刻','still',start)+btn('查关键镜头的词','inspect',p.key)+'</div><div class="box"><b>下次验收</b>　'+p.change+'</div>'+
 '<video controls playsinline preload="metadata" id="comparison" src="outputs/eleven-cuts.mp4#t='+(p.reel/24).toFixed(5)+'"></video><div class="bar"><small>上方为入剪文件，下方为放映版。按成片时间对齐。</small><button id="oneCase">只看这处</button></div>'+
 (pic?'<details><summary>原片连续帧与交付帧</summary>'+['source','final'].map(t=>'<a href="motion/'+pic+'-'+t+'.jpg" target="_blank"><img loading="lazy" src="motion/'+pic+'-'+t+'.jpg"></a>').join('')+'</details>':'')+
 '<p>'+link('technology.md','详细归因与编剧改动 ↗')+'</p>';
 const m=$('comparison');let clip=false;
 $('oneCase').onclick=()=>{m.currentTime=p.reel/24;clip=true;m.play()};
 m.ontimeupdate=()=>{if(clip&&m.currentTime>=(p.reel+p.end-p.at)/24){clip=false;m.pause()}};
}
function written(){
 const groups=['道口主镜','左舵座舱','隧道接触','施工段追压','翻车与玻璃','分岔全景','码头减速','采访建立'];
 return '<details class="pill"><summary>展开完整 34 段待拍时间表</summary>'+window.ROOM.draft.map(([t,a,s])=>'<article><h3 class="hi">'+esc(t)+'</h3><p>'+esc(a)+'</p><small>声音与剪接　'+esc(s)+'</small></article>').join('')+'</details>'+
 '<details class="pill"><summary>展开 8 段新指令，均未提交</summary>'+window.ROOM.ideas.map((v,i)=>'<h3>'+groups[i]+'</h3><pre>'+esc(v)+'</pre>').join('')+'</details>'
}
function draft(){
 pane.innerHTML='<div class="tag">REWRITE　/　未拍摄</div><h2>让每次追击都有代价</h2><p>下一稿把观众需要看懂的动作放在同一机位里。先静音看人车关系，再加对白和声音。以下均为待拍方案。</p><p>'+link('next.md','读完整导演稿、动作分镜和新提示词 ↗')+'</p>'+
 written()+issues.map((p,i)=>'<article><div class="bar"><h3>'+p.time+'　'+p.title+'</h3>'+btn('看原版','issue',i)+'</div><p>'+p.change+'</p></article>').join('');
}
document.addEventListener('click',e=>{
 const el=e.target.closest('[data-jump],[data-tab],[data-issue],[data-inspect],[data-window],[data-clip],[data-still]');
 if(!el)return;
 const d=el.dataset;
 if(d.tab!==undefined)tab(+d.tab);
 if(d.jump!==undefined)go(+d.jump,true);
 if(d.issue!==undefined){selected=+d.issue;go(cue(issues[selected]));tab(4)}
 if(d.inspect!==undefined){go(rows[+d.inspect-1].at);tab(2)}
 if(d.window!==undefined){let p=issues[+d.window];go(p.at,true,p.end)}
 if(d.clip!==undefined)$('once').click();
 if(d.still!==undefined)go(+d.still);
 if(d.tab!==undefined||d.issue!==undefined||d.inspect!==undefined){if(innerWidth>900)scrollTo(0,0);else $('right').scrollIntoView()}
});
sync(0);tab(0);
if(location.hash.startsWith('#shot=')){const n=Number(location.hash.slice(6));if(rows[n-1]){go(rows[n-1].at);tab(2)}}

from plan import *
pageshtml=[]
for n,r in enumerate(pages,1):
 blk=''.join(r['html'])
 if n!=1:blk=f'<h2>{r["title"]}</h2><p class="sub">{r["sub"]}</p>'+blk
 pageshtml.append(f'''<div class="wrap" id="page{n}"><section class="page {'dark' if r['dark'] else ''}"><header><div class="brand"><i class="logo"></i>镜头工程　/　CINEMATIC VFX</div><div>{r['label']}</div></header><div class="inside">{blk}</div><footer><div>{refs(r['sources'])}</div><div class="num">{n:02}　/　{len(pages):02}</div></footer></section></div>''')
opts=''.join(f'<option value="{i}">{i:02}　{r["title"]}</option>' for i,r in enumerate(pages,1))
html=f'''<!doctype html><html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{name}</title><style>{(Z/'style.css').read_text()}</style><main>{''.join(pageshtml)}</main><nav><button id="prev" title="上一页">←</button><select id="toc" aria-label="章节导航">{opts}</select><span id="status"></span><button id="next" title="下一页">→</button></nav>'''+'''<script>
const all=[...document.querySelectorAll('.wrap')],toc=document.querySelector('#toc'),statusText=document.querySelector('#status');let current=1;
function size(){const k=Math.min(1.35,(innerWidth-16)/1440,(innerHeight-85)/992);for(let s of all){s.style.width=k*1440+'px';s.style.height=k*992+'px';s.firstChild.style.transform='scale('+k+')'}}
function read(){let a=all.map(x=>Math.abs(x.getBoundingClientRect().top-24));current=1+a.indexOf(Math.min(...a));toc.value=current;statusText.textContent=current+' / '+all.length}
function go(n){let a=all[Math.min(all.length,Math.max(1,+n))-1];scrollTo(0,scrollY+a.getBoundingClientRect().top-24);read()}
document.querySelector('#prev').onclick=()=>go(current-1);document.querySelector('#next').onclick=()=>go(current+1);toc.onchange=()=>go(toc.value);addEventListener('resize',()=>{size();go(current)});addEventListener('scroll',read,{passive:true});addEventListener('keydown',e=>{if(['INPUT','SELECT','VIDEO'].includes(e.target.tagName))return;if(['ArrowRight','PageDown','ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();go(current+(['ArrowRight','PageDown'].includes(e.key)?1:-1))}});size();read();
const dx=document.querySelector('#dx'),bars=document.querySelectorAll('.par svg > path'),labels=document.querySelectorAll('.par svg g:last-child text');
function measure(){const n=Number(dx.value),d=n*4.5,f=n*.45;
document.querySelector('#distance').textContent=n+' cm';document.querySelector('#meters').textContent=(n/100).toFixed(2);document.querySelector('#error').textContent=(d-f).toFixed(2);
bars[0].setAttribute('d','M240 60H'+(240+d*6));bars[1].setAttribute('d','M240 155H'+(240+f*6));bars[2].setAttribute('d','M'+(240+f*6)+' 245H'+(240+d*6));bars[3].setAttribute('d','M240 40V269 M'+(240+f*6)+' 146V269 M'+(240+d*6)+' 40V269');[d,f,d-f].forEach((v,i)=>labels[i].textContent=v.toFixed(2)+' px')}
dx.oninput=measure;measure();
</script></html>'''
out.with_suffix('.html').write_text(html)
out.with_suffix('.md').write_text('\n\n'.join(doc)+'\n'+(Z/'appendix.md').read_text())

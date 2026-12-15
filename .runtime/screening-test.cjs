const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict')
const folder=path.resolve('research/2026-12-14-harbor-motion'),links=[],nodes=new Map()
class UI {
 constructor(){this.children=[];this.a={};this.currentTime=0;this.duration=6;this.playbackRate=1}
 appendChild(c){this.children.push(c)}
 append(...cs){this.children.push(...cs)}
 replaceChildren(){this.children=[]}
 setAttribute(a,b){this.a[a]=b}
 getAttribute(a){return this.a[a]}
 removeAttribute(a){delete this.a[a]}
 pause(){this.paused=true}
 load(){}
 set src(s){this.a.src=s;links.push(s)}
 set href(s){links.push(s)}
}
const document={createElement:()=>new UI(),getElementById(k){if(!nodes.has(k))nodes.set(k,new UI());return nodes.get(k)}}
vm.runInNewContext(fs.readFileSync('.runtime/screening.js','utf8'),{document,Image:UI})
const player=nodes.get('player');const list=nodes.get('playlist').children
for(const b of list){b.onclick();assert(nodes.get('notes').textContent);assert(nodes.get('beats').children.length>=2);player.onloadedmetadata()}
assert.equal(list.length,14);for(const l of links)assert(fs.existsSync(path.resolve(folder,l)),l)
nodes.get('forth').onclick();assert.equal(player.currentTime,1/24);nodes.get('back').onclick();assert.equal(player.currentTime,0)
nodes.get('slow').onclick();assert.equal(player.playbackRate,0.5)
for(const b of ['loop','silent'])nodes.get(b).onclick()
assert(player.loop && player.muted)
console.log({playableLinks:list.length,testedLinks:links.length,events:'pass'})

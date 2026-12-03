'use strict';
// Minimal DOM harness. This checks behavior, not browser layout or rendering.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
class Element {
  constructor(tag) { this.tagName=tag; this.attrs={}; this.children=[]; this.listeners={}; this.dataset={}; this._text=''; this.classList={toggle:(name,force)=>{const v=new Set((this.attrs.class||'').split(' ').filter(Boolean)); force?v.add(name):v.delete(name); this.attrs.class=[...v].join(' ');}}; }
  setAttribute(k,v){this.attrs[k]=String(v);if(k==='value')this.value=String(v);}
  getAttribute(k){return this.attrs[k];}
  append(...nodes){this.children.push(...nodes);}
  prepend(...nodes){this.children.unshift(...nodes);}
  replaceChildren(...nodes){this.children=[...nodes];this._text='';}
  addEventListener(k,fn){(this.listeners[k]??=[]).push(fn);}
  fire(k){for(const fn of this.listeners[k]||[])fn({preventDefault(){},key:'Enter',clientX:100,clientY:100});if(typeof this['on'+k]==='function')this['on'+k]();}
  set textContent(v){this.children=[];this._text=String(v);}
  get textContent(){return this._text+this.children.map(n=>typeof n==='string'?n:n.textContent).join('');}
  set innerHTML(v){throw Error('Untrusted HTML insertion is forbidden in the dashboard');}
  click(){this.fire('click');}
  getBoundingClientRect(){return {width:1000,height:650};}
  setPointerCapture(){}
  cloneNode(){return this;}
}
const page=new Element('html');
function walk(n){return [n,...n.children.filter(x=>typeof x!=='string').flatMap(walk)];}
function match(n,s){return s[0]==='.'?(n.attrs.class||'').split(' ').includes(s.slice(1)):n.tagName===s;}
function query(s){const parts=s.split(' ');let level=[page];for(const p of parts)level=level.flatMap(n=>walk(n).slice(1).filter(x=>match(x,p)));return level;}
const doc={documentElement:page,createElement:t=>new Element(t),createElementNS:(_,t)=>new Element(t),createTextNode:t=>{const n=new Element('#text');n.textContent=t;return n;},getElementById:id=>walk(page).find(n=>n.attrs.id===id),querySelector:s=>query(s)[0],querySelectorAll:query};
for(const id of ['run-title','run-meta','metrics','content','notice','footnote','theme','download-json','download-svg','run-data']){const n=new Element('div');n.setAttribute('id',id);page.append(n);}
const nav=new Element('nav');nav.setAttribute('class','nav');page.append(nav);
const agent={'@id':'a','@type':'Agent',name:'Agent A',status:'registered',createdAt:'2026-12-02T00:00:00Z'};
const task={'@id':'t','@type':'Task',title:'Task B',status:'completed',owner:'a',checks:['c'],createdAt:'2026-12-02T00:00:01Z'};
const evidence={'@id':'p','@type':'Evidence',title:'Proof C',summary:'</script><script>throw Error("injected")</script>',location:'test.log',createdAt:'2026-12-02T00:00:02Z'};
const edge={'@id':'h','@type':'Hyperedge',title:'One relation / three members',members:['a','t','p']};
const initial={agents:[agent],tasks:[],checks:[],evidence:[],hyperedges:[],messages:[]};
const latest={agents:[agent],tasks:[task,{'@id':'t2','@type':'Task',title:'Follow-up task',status:'pending',owner:'a',dependencies:['t'],checks:[]}],checks:[{'@id':'c',title:'Check D',status:'passed',task:'t',evidence:['p']}],evidence:[evidence],hyperedges:[edge],messages:[{'@id':'m',sender:'a',recipient:'a',body:'<img src=x onerror=alert(1)>',status:'unread'}]};
const data={'@id':'run','goal':{state:'known',value:'Harness run'},config:{humanCheckpoints:false},...latest,sources:[{'@id':'s','@type':'Source',title:'Source E'},{'@id':'s2','@type':'Source',title:'Source F'},{'@id':'s3','@type':'Source',title:'Source G'}],events:[{'@id':'e1',at:'2026-12-02T00:00:00Z',summary:'Started',snapshot:initial},{'@id':'e2',at:'2026-12-02T00:00:03Z',summary:'Finished',snapshot:latest}]};
doc.getElementById('run-data').textContent=JSON.stringify(data);
const sandbox={document:doc,localStorage:{getItem(){return null;},setItem(){}},matchMedia:()=>({matches:false}),Blob,URL,setTimeout,XMLSerializer:class{serializeToString(){return '<svg/>';}}};
const html=fs.readFileSync(path.join(__dirname,'../assets/dashboard.html'),'utf8');
assert.match(html, /<html lang="en" data-theme="dark">/);
assert.doesNotMatch(html, /id="theme"|prefers-color-scheme|qis-theme/);
const js=html.match(/<script>([\s\S]*?)<\/script>/)[1].replace('})();','globalThis.qisTest={readLayout,savedLayout};})();');
vm.runInNewContext(js,sandbox,{filename:'dashboard.html'});
assert.equal(doc.getElementById('run-title').textContent,'Harness run');
assert.equal(doc.getElementById('graph-count').textContent,'7 displayed / 7 records · 1 group relations');
assert.equal(query('.edge').length,1,'One n-ary region must remain one region');
assert.equal(query('.mesh')[0].children.length,3,'Three-member relation has a visible triangular mesh');
assert.match(doc.getElementById('footnote').textContent,/checkpoints off/);
query('.edge')[0].click();
assert.match(doc.getElementById('details').textContent,/Exact members/);
assert.match(doc.getElementById('details').textContent,/Agent A/);
query('.node').find(n=>n.attrs['data-id']==='p').click();
assert.match(doc.getElementById('details').textContent,/<script>throw Error/,'Untrusted source must appear only as literal text');
const slider=walk(page).find(n=>n.attrs.type==='range');
slider.value='0';slider.fire('input');
assert.equal(query('.node').length,0);
slider.value='1';slider.fire('input');
assert.equal(query('.node').length,1);
assert.equal(query('.metric .value')[0].textContent,'0','Replay must restore historical task counts');
slider.value='2';slider.fire('input');
assert.equal(query('.node').length,7);
assert.equal(query('.metric .value')[0].textContent,'1');
const scope=walk(page).find(n=>n.attrs['aria-label']==='Knowledge view');scope.value='literature';scope.fire('change');assert.equal(query('.node').length,4);scope.value='all';scope.fire('change');
const search=walk(page).find(n=>n.attrs.type==='search');search.value='Task B';search.fire('input');
assert.equal(query('.node').length,1);
search.value='';search.fire('input');
const findButton=text=>walk(page).find(n=>n.tagName==='button'&&n.textContent===text);
findButton('Collapse types').click();
assert.equal(query('.cluster').length,2,'Task and Source groups should collapse independently');
assert.equal(query('.node').length,4,'Two tasks and three sources collapse into two display nodes');
assert.equal(data.hyperedges[0].members.length,3,'Collapse must never mutate original membership');
query('.cluster').find(n=>n.attrs['data-id'].endsWith(':Source')).click();
assert.match(doc.getElementById('details').textContent,/Source E/);
assert.match(doc.getElementById('details').textContent,/Source F/);
assert.match(doc.getElementById('details').textContent,/Source G/);
findButton('Expand this group').click();
assert.equal(query('.cluster').length,1);
assert.equal(query('.node').length,6);
findButton('Expand all').click();
assert.equal(query('.node').length,7);
findButton('Collapse types').click();
let activeSlider=walk(page).find(n=>n.attrs.type==='range');activeSlider.value='1';activeSlider.fire('input');
assert.equal(query('.cluster').length,0,'Replay must not retain clusters from the future');
assert.equal(doc.getElementById('hyperedge-memberships').children.length,0,'Historical membership table must not leak future hyperedges');
activeSlider.value='2';activeSlider.fire('input');
assert.equal(query('.cluster').length,2);
findButton('Expand all').click();
query('.nav button').find(n=>n.textContent==='Work map').click();
assert.equal(query('.work-node').length,3,'Work map has one owner and two tasks');
assert.equal(query('.ownership').length,2);
assert.equal(query('.dependency').length,1);
query('.dependency')[0].click();
assert.match(doc.getElementById('details').textContent,/Task dependency/);
assert.match(doc.getElementById('details').textContent,/Follow-up task/);
const workSlider=walk(page).find(n=>n.attrs['aria-label']==='Work map recorded event cutoff');workSlider.value='1';workSlider.fire('input');
assert.equal(query('.work-node').length,0,'Historical work map must not show future tasks');
const nextWorkSlider=walk(page).find(n=>n.attrs['aria-label']==='Work map recorded event cutoff');nextWorkSlider.value='2';nextWorkSlider.fire('input');
assert.equal(query('.dependency').length,1);
query('.nav button').find(n=>n.textContent==='Inbox').click();
assert.match(doc.getElementById('content').textContent,/<img src=x onerror=alert\(1\)>/);
assert.equal(doc.getElementById('download-svg').disabled,true);
for(const name of ['Agents','Tasks','Checks','Evidence','Timeline','Hypergraph'])query('.nav button').find(n=>n.textContent===name).click();
assert.equal(query('.node').length,7);
// Large-run fixture exercises real grouping and layout bounds without a browser.
page.replaceChildren();
for(const name of ['run-title','run-meta','metrics','content','notice','footnote','theme','download-json','download-svg','run-data']){const n=new Element('div');n.setAttribute('id',name);page.append(n);}
const largeNav=new Element('nav');largeNav.setAttribute('class','nav');page.append(largeNav);
const sources=Array.from({length:100},(_,i)=>({'@id':'source-'+i,'@type':'Source',title:'Source '+i}));
doc.getElementById('run-data').textContent=JSON.stringify({'@id':'large-run',sources,hyperedges:[{'@id':'large-edge',title:'One hundred members',members:sources.map(n=>n['@id'])}],events:[]});
vm.runInNewContext(js,sandbox,{filename:'dashboard-large.html'});
assert.equal(query('.node').length,100);
assert.equal(query('.edge').length,1);
assert(query('.mesh')[0].children.length<300,'Large hyperedges must not create quadratic mesh elements');
for(const n of query('.node')){const coordinates=n.attrs.transform.match(/translate\(([^,]+),([^\)]+)\)/);assert(Number(coordinates[1])>=90&&Number(coordinates[1])<=910);assert(Number(coordinates[2])>=100&&Number(coordinates[2])<=545);}
findButton('Collapse types').click();
assert.equal(query('.node').length,1);
assert.equal(query('.cluster').length,1);
assert.equal(query('.edge').length,1,'The n-ary relation must survive display aggregation');
query('.cluster')[0].click();
assert.match(doc.getElementById('details').textContent,/Source 99/);
findButton('Expand this group').click();
assert.equal(query('.node').length,100);
console.log('Dashboard behavior checks passed: n-ary mesh, inspector, literal source text, historical replay, filters, collapse/expand, ownership/dependencies, tabs, and checkpoint status. Browser layout remains a separate check.');
for(const name of ['Hypergraph','Work map','Agents','Tasks','Checks','Inbox','Evidence','Timeline','Hypotheses','Analysis']){
  query('.nav button').find(n=>n.textContent===name).click();
  assert.ok(doc.getElementById('view-guide').textContent.length>60, name+' needs a plain explanation');
}
const layout=sandbox.qisTest.savedLayout();
assert.equal(layout.runId,'large-run');
assert.equal(sandbox.qisTest.readLayout(layout).positions.size,layout.positions.length);
assert.throws(()=>sandbox.qisTest.readLayout({...layout,runId:'other'}),/this run/);
assert.throws(()=>sandbox.qisTest.readLayout({...layout,positions:[{id:'source-0',x:Infinity,y:1,pinned:false}]}),/invalid position/);
assert.throws(()=>sandbox.qisTest.readLayout({...layout,positions:[{id:'unknown',x:1,y:1,pinned:false}]}),/unknown node/);
assert.throws(()=>sandbox.qisTest.readLayout({...layout,positions:[layout.positions[0],layout.positions[0]]}),/duplicate/);
console.log('Research tab guides and layout import validation passed.');

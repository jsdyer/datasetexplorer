import {portals,pairs,size,request,read} from './catalogues.mjs';
const $=id=>document.getElementById(id);
const node=(tag,value,cls='')=>Object.assign(document.createElement(tag),{textContent:value,className:cls});
const button=(label,onclick)=>Object.assign(node('button',label,'btn secondary'),{type:'button',onclick});
const link=(url,title)=>Object.assign(node('a',title+' ↗'),{href:url,target:'_blank',rel:'noopener noreferrer'});
const controls=['a','b','q','r'].map($),fields=['first','second'].map($);
const active=[],pinned=[null,null];
$('total').textContent=Object.keys(portals).length;
for(const [key,{label}] of Object.entries(portals))
 for(const select of controls.slice(0,2))select.add(new Option(label,key));
function set(a,b,q,r=''){
 for(const [i,v] of [a,b,q,r].entries())controls[i].value=v;
 clear();
}
function clear(){
 active.forEach(c=>c.abort());
 for(const f of fields){f.hidden=true;f.replaceChildren()}
 $('jump').hidden=true;
 pinned.fill(null);
 paint();
 const hash=new URLSearchParams(controls.map(c=>[c.id,c.value]));
 $('link').href='#'+hash;
 history.replaceState(null,'',location.pathname+'#'+hash);
}
function restore(){
 const p=new URLSearchParams(location.hash.slice(1));
 if(Object.hasOwn(portals,p.get('a'))&&Object.hasOwn(portals,p.get('b')))
  set(p.get('a'),p.get('b'),(p.get('q')||'').slice(0,120),(p.get('r')||'').slice(0,120));
 else set(...pairs[0].slice(1));
}
restore();
window.addEventListener('hashchange',()=>{if(location.hash.startsWith('#a='))restore()});
document.querySelectorAll('#jump a').forEach(a=>a.onclick=e=>{e.preventDefault();$(a.hash.slice(1)).focus()});
$('search').oninput=clear;
$('swap').onclick=()=>{const [a,b,q,r]=controls.map(c=>c.value);set(b,a,r||q,r?q:'')};
for(const [name,...args] of pairs){
 const b=button(name,()=>{set(...args);$('search').requestSubmit()});
 b.className='';$('presets').append(b);
}
function card(x){
 const article=node('article','','entry');
 article.append(node('h3',x.title),node('p',x.publisher),node('p',x.kind+' · Updated '+x.date,'stamp'),
  node('p','Licence · '+x.licence),node('p',x.formats.length?'Formats · '+x.formats.join(', '):'See record for file formats.'));
 const actions=node('div','','actions'); actions.append(link(x.link,'Open record'));
 article.append(actions);
 return article;
}
function paint(){
 const both=pinned.every(Boolean);
 $('compare').hidden=!pinned.some(Boolean);
 $('pinned').replaceChildren(...pinned.map((item,i)=>{
  if(!item)return node('p','Pin a record from '+(i?'the second':'the first')+' list.');
  const piece=card(item);
  piece.lastChild.append(button('Remove',()=>{pinned[i]=null;paint()}));
  return piece;
 }));
 const common=both?pinned[0].formats.filter(f=>pinned[1].formats.includes(f)):[];
 $('overlap').textContent=both?(common.length?'Shared format labels · '+common.join(', '):'No common file format was reported here. Check both records for details.'):'';
 $('download').hidden=!both;
 fields.forEach((f,i)=>f.querySelectorAll('button[data-url]').forEach(btn=>{
  const yes=btn.dataset.url===pinned[i]?.link;
  btn.textContent=yes?'Pinned ✓':'Pin record';btn.setAttribute('aria-pressed',String(yes));
 }));
}
$('download').onclick=()=>{
 const rows=[['Portal','Title','Publisher','Licence','Metadata date','Format labels','Source'],...pinned.map(x=>[x.portal,x.title,x.publisher,x.licence,x.date,x.formats.join(' | '),x.link])];
 const csv=rows.map(row=>row.map(x=>'"'+x.replace(/^([\s\x00-\x1f]*[=+@-])/,"'$1").replaceAll('"','""')+'"').join(',')).join('\r\n');
 const href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
 Object.assign(node('a',''),{href,download:'catalogue-pair.csv'}).click(); setTimeout(()=>URL.revokeObjectURL(href),3000);
};
async function load(i,id,q,page=0){
 const f=fields[i],p=portals[id];
 active[i]?.abort();
 const c=active[i]=new AbortController();
 f.hidden=false;
 const status=node('p','Searching for “'+q+'”…');status.setAttribute('role','status');
 const api=request(id,q,page);
 f.replaceChildren(node('h2',p.label),status,link(api,'Source response'));
 if(page)f.focus();
 try{
  const response=await fetch(api,{credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.any([c.signal,AbortSignal.timeout(22000)])});
  if(!response.ok)throw Error();
  const {total,rows}=read(id,await response.json());
  if(c.signal.aborted)return;
  const end=page*size+rows.length;
  status.textContent='“'+q+'” · '+(rows.length?(page*size+1)+'–'+end+' of '+total.toLocaleString('en-CA')+' results':total?'No further results available.':'No matches. Try another term or language.');
  rows.forEach(x=>{
   const piece=card(x);
   if(x.summary){const d=node('details','');d.append(node('summary','Description excerpt'),node('p',x.summary));piece.insertBefore(d,piece.lastChild)}
   const pin=button('Pin record',()=>{pinned[i]=pinned[i]?.link===x.link?null:{...x,portal:p.label};paint();if(pinned.every(Boolean))$('compare').scrollIntoView({block:'start'})});
   pin.dataset.url=x.link;piece.lastChild.append(pin);
   f.append(piece);
  });
  const nav=node('div','','actions');
  if(page)nav.append(button('← Previous',()=>load(i,id,q,page-1)));
  if(rows.length===size&&end<total)nav.append(button('Next →',()=>load(i,id,q,page+1)));
  f.append(nav);paint();
 }catch{
  if(c.signal.aborted)return;
  status.textContent='Could not read this page. Try different words or check the source.';
  f.append(button('Try again',()=>load(i,id,q,page)));
  if(page)f.append(button('← Previous',()=>load(i,id,q,page-1)));
 }
}
$('search').onsubmit=e=>{
 e.preventDefault();clear();
 const [a,b,q,r]=controls.map(c=>c.value.trim());
 if(!q){$('q').focus();return}
 $('jump').hidden=false;
 load(0,a,q);load(1,b,r||q);
};

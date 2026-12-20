import {filter,messages,snapshot,years} from './model.mjs';

const el = id=>document.getElementById('sg-'+id);
const node=(tag,text='',cls='')=>Object.assign(document.createElement(tag),{textContent:text,className:cls});
const link=(href,title,cls)=>Object.assign(node('a',title,cls),{href,referrerPolicy:'no-referrer'});
const day=s=>s ? s.slice(0,10) : 'unspecified';
const stamp=s=>s.slice(0,16).replace('T',' ')+' UTC';

function card(r,from,to) {
  const article=node('article','','panel');
  const head=node('div','','sg-header');
  head.append(node('span',r.agency),node('span',r.format,'tag'));
  const heading=node('h3');
  heading.append(link('https://data.gov.sg/datasets/'+r.id+'/view',r.title+' ↗','sg-title'));
  article.append(head,heading,node('p',r.id,'stamp sg-id'));
  const coverage=r.start||r.end ? day(r.start)+' – '+day(r.end) : 'Unspecified';
  article.append(node('p','Coverage · '+coverage,'sg-range'));
  if (r.start && r.end && to>from) {
    const bar=node('div','','sg-bar'), span=node('div');
    bar.setAttribute('aria-hidden','true');
    span.style.marginLeft=100*(Date.parse(r.start)-from)/(to-from)+'%';
    span.style.width=100*(Date.parse(r.end)-Date.parse(r.start))/(to-from)+'%';
    bar.append(span);
    article.append(bar);
  }
  const details=node('details');
  details.append(node('summary','Updated '+day(r.updated)+' · Source dates'),
    node('p','Created '+r.created),node('p','Updated '+r.updated),
    node('p','Coverage start '+(r.start??'unspecified')),node('p','Coverage end '+(r.end??'unspecified')),
    link('https://data.gov.sg/collections/'+r.collectionId+'/view',r.collection+' · Collection '+r.collectionId+' ↗'));
  article.append(details);
  return article;
}

function setup(rows) {
  const query=el('query'),collection=el('collection'),year=el('year');
  const groups=new Map(rows.map(r=>[r.collectionId,r.collection]));
  el('total').textContent=rows.length;
  el('scope').textContent='datasets across '+groups.size+' collections';
  const dated=rows.filter(r=>r.start&&r.end);
  const from=Math.min(...dated.map(r=>Date.parse(r.start))),to=Math.max(...dated.map(r=>Date.parse(r.end)));
  if(dated.length) el('scale').textContent='Bars share a scale from '+new Date(from).getUTCFullYear()+' to '+new Date(to).getUTCFullYear()+'.';
  collection.add(new Option('All collections',''));
  for (const [id,title] of [...groups].sort((a,b)=>a[1].localeCompare(b[1]))) collection.add(new Option(title,id));
  year.add(new Option('All years',''));
  for (const y of years(rows)) year.add(new Option(y,y));
  function draw(){
    const result=filter(rows,query.value,collection.value,year.value);
    el('count').textContent=result.length+' of '+rows.length+' datasets';
    el('results').replaceChildren(...result.map(r=>card(r,from,to)));
    el('empty').hidden=!!result.length;
    const settings=new URLSearchParams();
    for(const [k,v] of [['q',query.value],['collection',collection.value],['year',year.value]]) if(v)settings.set(k,v);
    el('share').href=location.pathname+(settings.size?'#'+settings:'');
  }
  function restore(params){
    query.value=(params.get('q')||'').slice(0,150);
    collection.value=params.get('collection')||'';
    year.value=params.get('year')||'';
    if (collection.selectedIndex<0) collection.selectedIndex=0;
    if (year.selectedIndex<0) year.selectedIndex=0;
    draw();
  }
  for(const term of ['resale','rainfall','food','GeoJSON']){
    if(!filter(rows,term).length)continue;
    const button=node('button',term);
    button.onclick=()=>restore(new URLSearchParams({q:term}));
    el('ideas').append(button);
  }
  el('clear').onclick=()=>{restore(new URLSearchParams());query.focus()};
  query.oninput=collection.onchange=year.onchange=draw;
  const read=()=>restore(new URLSearchParams(location.hash.slice(1)));
  window.addEventListener('hashchange',read);
  read();
  el('search').hidden=false;
}
const status=el('status');
try{
  const response=await fetch('../singapore.json',{credentials:'omit',cache:'no-cache'});
  if(!response.ok)throw Error();
  const doc=await response.json(),rows=snapshot(doc);
  const stale=doc.checkedAt && Date.now()-Date.parse(doc.checkedAt)>42*3600000;
  const notes=[doc.checkedAt?'Checked '+stamp(doc.checkedAt)+'.':'',messages[doc.status]];
  if (stale) notes.push('A daily check is overdue.');
  if(!rows.length)notes.push('No previous copy is available.');
  else if(doc.status!=='ok')notes.push('Showing the copy saved '+stamp(doc.lastSuccessAt)+'.');
  status.textContent=notes.filter(Boolean).join(' ');
  status.classList.toggle('alert',doc.status!=='ok'||!!stale);
  if(rows.length)setup(rows);
}catch{
  status.textContent='Could not verify the saved metadata. Open data.gov.sg above to search directly.';
  status.classList.add('alert');
}

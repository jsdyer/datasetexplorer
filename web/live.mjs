import {resourcePreview,renderPreview} from './preview.mjs';
import {tablePreview,publicResource} from './preview-model.mjs';
const $=id=>document.getElementById(id),el=(tag,text)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e;};
const local=value=>typeof value==='string'?value:value?.en||value?.fr||'';
let token=0,offset=0;

export function daily(){
 token++;
 for(const id of ['daily','formats','refine','check-live','live-help'])$(id).hidden=false;
 $('live').hidden=true;
 $('submit').textContent='Search';
 $('check-live').disabled=!$('query').value.trim();
}

async function search(start=0){
 const query=$('query').value.trim();
 if(!query)return;
 const request=++token;
 offset=start;
 for(const id of ['daily','formats','refine','check-live','live-help'])$(id).hidden=true;
 $('live').hidden=false;
 $('submit').textContent='Search daily copy';
 $('live-pages').hidden=true;
 $('portal-link').href='https://search.open.canada.ca/opendata/?'+new URLSearchParams({search_text:query});
 $('live-title').textContent='Live portal results for “'+query+'”';
 $('live-title').focus();
 $('live-status').textContent='Checking Canada’s portal without daily filters…';
 $('live-results').replaceChildren();
 try{
  const url='https://open.canada.ca/data/api/3/action/package_search?'+new URLSearchParams({q:query,rows:10,start:offset});
  const response=await fetch(url,{credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(30000)});
  if(!response.ok)throw Error('Portal unavailable');
  const data=await response.json();
  if(!data.success||!Array.isArray(data.result?.results))throw Error('Unexpected response');
  if(request!==token)return;
  const count=data.result.count;
  $('live-status').textContent=(count?count.toLocaleString()+' current records · showing '+(offset+1)+'–'+(offset+data.result.results.length)+'.':'No current matches.')+' The portal uses its own search and ordering. Edit the words to return to the daily copy.';
  for(const record of data.result.results){
   const card=el('article');card.className='card';const title=el('h3',local(record.title_translated)||local(record.title)||record.name);card.append(title,el('p',(local(record.organization?.title)||'Publisher not supplied')+' · '+(record.metadata_modified||'Update date not supplied')));
   const anchor=Object.assign(el('a','Open official record'),{href:'https://open.canada.ca/data/en/dataset/'+encodeURIComponent(record.id),target:'_blank',rel:'noopener noreferrer'});card.append(anchor);
   const text=local(record.notes_translated)||local(record.notes);if(text)card.append(el('p',text.slice(0,1000)));
   card.append(el('p','Licence: '+(local(record.license_title)||record.license_id||'Check publisher')));
   const details=el('details');details.append(el('summary',(record.resources||[]).length+' published resources'));
   for(const resource of (record.resources||[]).slice(0,100)){try{
    const url=publicResource(resource.url),name=local(resource.name_translated)||local(resource.name)||resource.format||'Resource',row=el('p');row.append(Object.assign(el('a',name+' · '+(resource.format||'format unspecified')),{href:url,target:'_blank',rel:'noopener noreferrer'}));details.append(row);
    if(/csv|json/i.test(resource.format||''))details.append(resourcePreview(name,url,resource.format));
   }catch{}}
   if(record.resources?.length>100)details.append(el('p','Showing the first 100 resources. Open the official record for the full list.'));
   card.append(details);$('live-results').append(card);
  }
  $('live-pages').hidden=count<=10;
  $('live-prev').disabled=offset===0;
  $('live-next').disabled=offset+10>=count;
 }catch{
  if(request!==token)return;
  $('live-results').replaceChildren();
  $('live-status').textContent='The live catalogue could not be reached here. Open the portal directly below, or return to the daily results.';
 }
}
$('check-live').addEventListener('click',()=>search());
$('back').addEventListener('click',()=>{daily();$('result-heading').focus();});
$('live-prev').addEventListener('click',()=>search(Math.max(0,offset-10)));
$('live-next').addEventListener('click',()=>search(offset+10));
$('preview-file').addEventListener('change',async event=>{try{const file=event.target.files[0];if(!file)return;if(file.size>2_000_000)throw Error('Choose a CSV or JSON file under 2 MB.');renderPreview($('local-preview'),tablePreview(await file.text(),file.name));}catch(error){$('local-preview').textContent=error.message;}event.target.value='';});

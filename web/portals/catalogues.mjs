// Paths are fixed here. Query strings can select a catalogue, never a host.
export const size=5;
const ckan=(label,base,detail=base+'/dataset/')=>({label,base,type:'ckan',detail});
const socrata=(label,base)=>({label,base,type:'socrata'});
const udata=(label,base)=>({label,base,type:'udata'});
const ods=(label,base)=>({label,base,type:'ods'});
export const portals={
 CA:ckan('Canada · Federal','open.canada.ca/data','open.canada.ca/data/en/dataset/'),
 BC:ckan('British Columbia','catalogue.data.gov.bc.ca'),
 OT:ckan('Ontario','data.ontario.ca'),
 QC:ckan('Québec','www.donneesquebec.ca/recherche'),
 NS:socrata('Nova Scotia','data.novascotia.ca'),
 VAN:ods('Vancouver','opendata.vancouver.ca'),
 CAL:socrata('Calgary','data.calgary.ca'),
 EDM:socrata('Edmonton','data.edmonton.ca'),
 S:socrata('New York City','data.cityofnewyork.us'),
 CHI:socrata('Chicago','data.cityofchicago.org'),
 HI:socrata('Honolulu','data.honolulu.gov'),
 CO:socrata('Colombia','www.datos.gov.co'),
 BA:ckan('Buenos Aires','data.buenosaires.gob.ar'),
 UK:ckan('United Kingdom','ckan.publishing.service.gov.uk','www.data.gov.uk/dataset/'),
 FR:udata('France','www.data.gouv.fr'),
 PAR:ods('Paris','opendata.paris.fr'),
 BRU:ods('Brussels','opendata.brussels.be'),
 LU:udata('Luxembourg','data.public.lu'),
 DE:ckan('Germany','ckan.govdata.de','www.govdata.de/suche/daten/'),
 CH:ckan('Switzerland','opendata.swiss','opendata.swiss/en/dataset/'),
 SI:ckan('Slovenia','podatki.gov.si'),
 JP:ckan('Japan · G-Spatial','www.geospatial.jp/ckan'),
 QLD:ckan('Queensland','www.data.qld.gov.au'),
 SA:ckan('South Australia','data.sa.gov.au/data'),
 WA:ckan('Western Australia','catalogue.data.wa.gov.au'),
 ACT:socrata('Australian Capital Territory','www.data.act.gov.au'),
 HDX:ckan('Worldwide · Humanitarian Data Exchange','data.humdata.org')
};
export const pairs=[
 ['Water · BC & UK','BC','UK','water'],
 ['Housing · Vancouver & NYC','VAN','S','housing'],
 ['Floods · Ontario & Québec','OT','QC','flood','inondation'],
 ['Cycling · Calgary & Paris','CAL','PAR','bicycle','vélo'],
 ['Water · Colombia & Argentina','CO','BA','agua'],
 ['Ethiopia · HDX & Canada','HDX','CA','Ethiopia'],
 ['Transit · Japan & Australia','JP','QLD','交通','transport']
];
export function request(id,q,page=0){
 if(!Object.hasOwn(portals,id)||!q.trim()||q.length>120||!Number.isSafeInteger(page)||page<0)throw Error('Check your search.');
 const {type,base}=portals[id],offset=page*size;
 let url='https://'+base,params;
 if(type==='socrata'){
  url='https://api.us.socrata.com/api/catalog/v1';
  params={q,domains:base,limit:size,offset};
 }else if(type==='udata'){
  url+='/api/1/datasets/';
  params={q,page_size:size,page:page+1};
 }else if(type==='ods'){
  url+='/api/explore/v2.1/catalog/datasets';
  params={where:'search('+JSON.stringify(q)+')',limit:size,offset};
 }else{
  url+='/api/3/action/package_search';
  params={q,rows:size,start:offset};
 }
 return url+'?'+new URLSearchParams(params);
}
function local(v){
 if(typeof v==='string')return v.trim();
 if(v && typeof v==='object')return ['en','fr','de','it',...Object.keys(v)].map(k=>v[k]).find(s=>typeof s==='string'&&s.trim())||'';
 return '';
}
const useful=v=>v&&!/^(none|null|other|unspecified)$/i.test(v)?v:'';
const path=v=>{if(!v||typeof v!=='string'||/^\.{1,2}$/.test(v))throw Error('Missing ID');return encodeURIComponent(v)};
function item(id,r){
 const {type,base,detail}=portals[id], root='https://'+base;
 let title,publisher,licence,date,link,formats,kind,summary;
 if(type==='socrata'){
  const s=r.resource;
  if(!/^[a-z0-9]{4}-[a-z0-9]{4}$/i.test(s.id))throw Error('Invalid record ID');
  title=s.name; publisher=s.attribution; date=s.metadata_updated_at; link=root+'/d/'+s.id; kind=s.type;
  summary=s.description;
 }else if(type==='ods'){
  const m=r.metas.default;
  title=m.title; publisher=m.publisher; licence=m.license; date=m.modified;
  link=root+'/explore/dataset/'+path(r.dataset_id)+'/information/';
  kind=r.has_records?'Data table':'Catalogue entry';summary=m.description;
 }else{
  const fr=type==='udata';
  title=local(r.title_translated)||local(r.title)||r.name;
  publisher=local(r.organization?.title_translated)||local(r.organization?.title)||r.organization?.name;
  licence=fr?r.license:useful(local(r.license_title))||r.license_id;
  date=fr?r.last_modified:r.metadata_modified;
  if(fr){
   const page=new URL(r.page);
   if(page.origin!==root||page.username||page.password)throw Error('Unknown record URL');
   link=page.href;
  }else link='https://'+detail+(id==='UK'?path(r.id)+'/':'')+path(id==='CA'?r.id:r.name);
  formats=[...new Set((r.resources||[]).map(f=>local(f.format).trim().toUpperCase()).filter(Boolean))];
  summary=fr?r.description:local(r.notes_translated)||local(r.notes);
 }
 return {title:local(title)||'Untitled record',publisher:local(publisher)||portals[id].label,
  date:local(date).slice(0,10)||'Unknown',licence:useful(local(licence))||'Check source',
  formats:formats||[],kind:local(kind)||'Dataset',link,summary:local(summary).replace(/<[^>]*>/g,' ').replace(/\s+/g,' ').trim().slice(0,360)};
}
export function read(id,j){
 const [total,rows]=({ckan:[j.success&&j.result?.count,j.result?.results],udata:[j.total,j.data],
   socrata:[j.resultSetSize,j.results],ods:[j.total_count,j.results]})[portals[id].type];
 if(!Number.isSafeInteger(total)||total<0||!Array.isArray(rows)||rows.length>size||rows.length>total)throw Error('Unsupported catalogue reply');
 return {total,rows:rows.map(r=>item(id,r))};
}

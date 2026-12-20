const when = s => typeof s==='string' && Number.isFinite(Date.parse(s));
export const messages = {
  missing:'Access is not configured.', rejected:'The service rejected access.', quota:'The request limit was reached.',
  upstream:'The catalogue service did not respond normally.', invalid:'The check found unexpected data.',
  pending:'The first check is pending.', ok:''
};
export function snapshot(doc) {
  const {status,checkedAt,lastSuccessAt,sample} = doc;
  if (!Object.hasOwn(messages,status)) throw Error();
  if (status==='pending' && !sample && !checkedAt && !lastSuccessAt) return [];
  if (!when(checkedAt) || Date.parse(checkedAt)>Date.now()+300000) throw Error();
  if (!sample && !lastSuccessAt && status!=='ok') return [];
  if (!sample || !when(lastSuccessAt) || sample.checkedAt!==lastSuccessAt ||
      Date.parse(lastSuccessAt)>Date.parse(checkedAt) || (status==='ok')!==(lastSuccessAt===checkedAt)) throw Error();
  const rows=sample.datasets;
  if (!Array.isArray(rows) || !rows.length || rows.length>3000 || new Set(rows.map(r=>r.id)).size!==rows.length) throw Error();
  for (const r of rows) {
    if (!/^d_[a-f0-9]{32}$/.test(r.id) || !/^[1-9][0-9]{0,9}$/.test(r.collectionId) ||
        ![r.title,r.collection,r.agency,r.format].every(v=>typeof v==='string' && v.trim()) ||
        !when(r.updated) || !when(r.created) || ![r.start,r.end].every(v=>v===null || when(v)) ||
        (r.start && r.end && Date.parse(r.start)>Date.parse(r.end))) throw Error();
  }
  return [...rows].sort((a,b)=>Date.parse(b.updated)-Date.parse(a.updated)||a.title.localeCompare(b.title));
}
const year=s=>Number(s.slice(0,4));
export function years(rows) {
  const set=new Set();
  for (const r of rows) if (r.start && r.end) {
    for(let y=year(r.start);y<=year(r.end);y++) set.add(y);
  }
  return [...set].sort((a,b)=>b-a);
}
export function filter(rows,q,collection,y) {
  const words=q.trim().toLowerCase().split(/\s+/);
  return rows.filter(r=>{
    if (collection && collection!==r.collectionId) return false;
    if (y && !(r.start && r.end && year(r.start)<=+y && year(r.end)>=+y)) return false;
    const text=[r.title,r.agency,r.collection,r.collectionId,r.id,r.format].join(' ').toLowerCase();
    return words.every(w=>text.includes(w));
  });
}

import test from 'node:test';
import assert from 'node:assert/strict';
import {snapshot,filter,years} from '../web/singapore/model.mjs';

const stamp='2026-01-01T01:00:00Z';
const first={id:'d_'+'a'.repeat(32),collectionId:'189',collection:'Singapore homes',agency:'HDB',title:'Resale flats',created:stamp,updated:stamp,format:'CSV',start:'2012-12-01T08:00:00+08:00',end:'2013-01-01T00:00:00+08:00'};
const second={...first,id:'d_'+'b'.repeat(32),collectionId:'8123',title:'Monthly housing files',end:null};
const rows=[first,second], sample={datasets:rows,checkedAt:stamp};
const doc={sample,checkedAt:stamp,lastSuccessAt:stamp,status:'ok'};
test('search matches all words, IDs and local calendar years, including partial years',()=>{
 assert.deepEqual(years(rows),[2013,2012]);
 assert.deepEqual(filter(rows,'HDb   resale'),[first]);
 assert.deepEqual(filter(rows,second.id),[second]);
 assert.deepEqual(filter(rows,'','189','2013'),[first]);
 assert.deepEqual(filter(rows,'','','2012'),[first]);
 assert.deepEqual(filter(rows,'flats','8123'),[]);
 assert.deepEqual(filter(rows,'','','2014'),[]);
});
test('reject malformed links, duplicate IDs, reversed dates and overstated status',()=>{
 assert.equal(snapshot(doc).length,2);
 for (const datasets of [[first,first],[{...first,id:'https://example.org'}],[{...first,end:'2000-01-01T00:00:00Z'}]]) {
   assert.throws(()=>snapshot({...doc,sample:{...sample,datasets}}));
 }
 assert.throws(()=>snapshot({...doc,checkedAt:'2026-01-02T00:00:00Z'}));
 assert.equal(snapshot({...doc,status:'quota',checkedAt:'2026-01-02T00:00:00Z'}).length,2);
});

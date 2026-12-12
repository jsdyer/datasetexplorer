import test from 'node:test';
import assert from 'node:assert/strict';
import {request,read,portals} from '../web/portals/catalogues.mjs';
test('queries, page offsets and language are local to each source',()=>{
 for(const id of Object.keys(portals)) {
  const u=new URL(request(id,'inondation & neige',2));
  assert.equal(u.protocol,'https:');
  assert.ok(u.searchParams.get('q')==='inondation & neige'||u.searchParams.get('where')==='search("inondation & neige")');
  assert.equal(u.searchParams.get('start')||u.searchParams.get('offset')||u.searchParams.get('page'),portals[id].type==='udata'?'3':'10');
 }
 assert.throws(()=>request('constructor','ok'));
 assert.throws(()=>request('https://example.org','x'));
 assert.equal(new URL(request('VAN','a")')).searchParams.get('where'),'search("a\\")")');
});
test('valid empty is different from rejected and malformed',()=>{
 assert.throws(()=>read('BC',{success:false,result:{count:0,results:[]}}));
 assert.throws(()=>read('OT',{success:true,result:{count:2}}));
 assert.deepEqual(read('S',{resultSetSize:0,results:[]}),{total:0,rows:[]});
 assert.throws(()=>read('FR',{total:1,data:[{page:'https://other.example/'}]}));
});
test('CKAN localised fields, reported formats and safe deep link',()=>{
 const {rows:[r]}=read('CH',{success:true,result:{count:1,results:[{name:'a-map',title:{de:'Wasser'},resources:[{format:'CSV'},{format:'csv'}]}]}});
 assert.equal(r.title,'Wasser'); assert.deepEqual(r.formats,['CSV']);
 assert.equal(r.link,'https://opendata.swiss/en/dataset/a-map');
});
test('additional Socrata portal without an app change',()=>{
 portals.ext={type:'socrata',base:'example.org',label:'Example'};
 const u=new URL(request('ext','parks'));
 assert.equal(u.searchParams.get('domains'),'example.org');
 const out=read('ext',{resultSetSize:1,results:[{resource:{id:'abcd-1234',name:'Parks'}}]});
 assert.equal(out.rows[0].link,'https://example.org/d/abcd-1234');
 delete portals.ext;
});
